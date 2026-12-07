from typing import Any

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.core.external import msg_sec_check
from app.core.security import utc_now
from app.models.social import ChatMessage, Conversation, MatchRequest
from app.models.user import User
from app.services.common import assert_match_eligible, create_notification, is_blocked_between
from app.services.subscribe import maybe_push_offline_subscribe
from app.ws.manager import ws_manager


def canonical_pair(user_id_1: int, user_id_2: int) -> tuple[int, int]:
    return (user_id_1, user_id_2) if user_id_1 < user_id_2 else (user_id_2, user_id_1)


def find_conversation(db: Session, user_id_1: int, user_id_2: int) -> Conversation | None:
    a_id, b_id = canonical_pair(user_id_1, user_id_2)
    return (
        db.query(Conversation)
        .filter(Conversation.user_a_id == a_id, Conversation.user_b_id == b_id)
        .first()
    )


def get_or_create_conversation(
    db: Session,
    user_id_1: int,
    user_id_2: int,
    *,
    initiator_id: int | None = None,
    status: str = "active",
) -> tuple[Conversation, bool]:
    a_id, b_id = canonical_pair(user_id_1, user_id_2)
    conv = (
        db.query(Conversation)
        .filter(Conversation.user_a_id == a_id, Conversation.user_b_id == b_id)
        .first()
    )
    if conv:
        return conv, False
    conv = Conversation(
        user_a_id=a_id,
        user_b_id=b_id,
        status=status,
        initiator_id=initiator_id,
        initiator_msg_count=0,
    )
    db.add(conv)
    db.flush()
    return conv, True


def serialize_message(msg: ChatMessage, client_msg_id: str | None = None) -> dict[str, Any]:
    payload = {
        "id": msg.id,
        "conversation_id": msg.conversation_id,
        "sender_id": msg.sender_id,
        "receiver_id": msg.receiver_id,
        "msg_type": msg.msg_type,
        "content": msg.content,
        "is_read": msg.is_read,
        "created_at": msg.created_at.isoformat(),
    }
    if client_msg_id:
        payload["client_msg_id"] = client_msg_id
    return payload


def persist_chat_message(
    db: Session,
    conv: Conversation,
    sender_id: int,
    msg_type: str,
    content: str,
    *,
    count_as_icebreaker: bool = False,
    is_read: bool = False,
) -> ChatMessage:
    receiver_id = conv.user_b_id if sender_id == conv.user_a_id else conv.user_a_id
    now = utc_now()
    msg = ChatMessage(
        conversation_id=conv.id,
        sender_id=sender_id,
        receiver_id=receiver_id,
        msg_type=msg_type,
        content=content,
        is_read=is_read,
        created_at=now,
    )
    db.add(msg)
    conv.last_message_preview = "[图片]" if msg_type == "image" else content[:60]
    conv.last_message_at = now
    if not is_read:
        if receiver_id == conv.user_a_id:
            conv.user_a_unread += 1
        else:
            conv.user_b_unread += 1
    if count_as_icebreaker:
        conv.initiator_msg_count = int(conv.initiator_msg_count or 0) + 1
    db.flush()
    return msg


def _accept_pending_match(db: Session, conv: Conversation, replier_id: int) -> None:
    if not conv.initiator_id:
        return
    req = (
        db.query(MatchRequest)
        .filter(
            MatchRequest.from_user_id == conv.initiator_id,
            MatchRequest.to_user_id == replier_id,
            MatchRequest.status == "pending",
        )
        .order_by(MatchRequest.id.desc())
        .first()
    )
    if not req:
        return
    req.status = "accepted"
    req.handled_at = utc_now()
    create_notification(
        db,
        user_id=conv.initiator_id,
        category="match",
        title="牵线已开通",
        content="对方已回复你的牵线，现在可以免费畅聊了。",
        related_id=conv.id,
    )


async def send_chat_message(
    db: Session,
    conversation_id: int,
    sender_id: int,
    msg_type: str,
    content: str,
    client_msg_id: str | None = None,
) -> ChatMessage:
    conv = db.get(Conversation, conversation_id)
    if not conv:
        raise HTTPException(status_code=404, detail="会话不存在")
    if sender_id not in (conv.user_a_id, conv.user_b_id):
        raise HTTPException(status_code=403, detail="无权向该会话发送消息")

    sender = db.get(User, sender_id)
    if not sender or sender.status != "active":
        raise HTTPException(status_code=403, detail="账号不可用")
    assert_match_eligible(db, sender)

    receiver_id = conv.user_b_id if sender_id == conv.user_a_id else conv.user_a_id
    if conv.status == "blocked" or is_blocked_between(db, sender_id, receiver_id):
        raise HTTPException(status_code=403, detail="因拉黑关系限制，无法发送消息")
    if conv.status == "rejected":
        raise HTTPException(status_code=403, detail="对方已拒绝牵线，无法继续发送消息")
    if msg_type not in ("text", "image"):
        raise HTTPException(status_code=400, detail="不支持的消息类型")

    cleaned = content.strip()
    if not cleaned:
        raise HTTPException(status_code=400, detail="消息内容不能为空")
    if msg_type == "text":
        safety = msg_sec_check(cleaned)
        if not safety.passed:
            raise HTTPException(status_code=400, detail=f"消息未通过内容安全审核：{safety.reason}")

    count_as_icebreaker = False
    if conv.status == "pending_reply" and conv.initiator_id == sender_id:
        if int(conv.initiator_msg_count or 0) >= 2:
            raise HTTPException(status_code=403, detail="破冰消息已达 2 条上限，等待对方回复或同意后即可畅聊")
        count_as_icebreaker = True
    elif conv.status == "pending_reply" and conv.initiator_id != sender_id:
        conv.status = "active"
        _accept_pending_match(db, conv, sender_id)

    msg = persist_chat_message(
        db,
        conv,
        sender_id,
        msg_type,
        cleaned,
        count_as_icebreaker=count_as_icebreaker,
    )
    receiver = db.get(User, receiver_id)
    if receiver:
        maybe_push_offline_subscribe(db, receiver, content=msg.content, related_id=msg.id)

    db.commit()
    db.refresh(msg)

    event_payload = {"type": "new_message", "data": serialize_message(msg, client_msg_id=client_msg_id)}
    await ws_manager.send_to_user(receiver_id, event_payload)
    await ws_manager.send_to_user(sender_id, event_payload)
    return msg


async def mark_conversation_read(db: Session, conversation_id: int, reader_id: int) -> int:
    conv = db.get(Conversation, conversation_id)
    if not conv:
        raise HTTPException(status_code=404, detail="会话不存在")
    if reader_id not in (conv.user_a_id, conv.user_b_id):
        raise HTTPException(status_code=403, detail="无权操作该会话")

    other_id = conv.user_b_id if reader_id == conv.user_a_id else conv.user_a_id
    updated = (
        db.query(ChatMessage)
        .filter(
            ChatMessage.conversation_id == conv.id,
            ChatMessage.receiver_id == reader_id,
            ChatMessage.is_read.is_(False),
        )
        .update({ChatMessage.is_read: True})
    )
    if reader_id == conv.user_a_id:
        conv.user_a_unread = 0
    else:
        conv.user_b_unread = 0
    db.commit()

    await ws_manager.send_to_user(
        other_id,
        {"type": "read_receipt", "data": {"conversation_id": conv.id, "reader_id": reader_id}},
    )
    return updated
