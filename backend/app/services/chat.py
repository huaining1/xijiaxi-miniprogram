from typing import Any

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.core.external import check_text_safety
from app.core.security import utc_now
from app.models.social import ChatMessage, Conversation
from app.services.common import is_blocked_between
from app.ws.manager import ws_manager


def get_or_create_conversation(db: Session, user_id_1: int, user_id_2: int) -> tuple[Conversation, bool]:
    a_id, b_id = (user_id_1, user_id_2) if user_id_1 < user_id_2 else (user_id_2, user_id_1)
    conv = (
        db.query(Conversation)
        .filter(Conversation.user_a_id == a_id, Conversation.user_b_id == b_id)
        .first()
    )
    if conv:
        return conv, False
    conv = Conversation(user_a_id=a_id, user_b_id=b_id)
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

    receiver_id = conv.user_b_id if sender_id == conv.user_a_id else conv.user_a_id
    if is_blocked_between(db, sender_id, receiver_id):
        raise HTTPException(status_code=403, detail="因拉黑关系限制，无法发送消息")

    cleaned = content.strip()
    if not cleaned:
        raise HTTPException(status_code=400, detail="消息内容不能为空")
    if msg_type == "text":
        safety = check_text_safety(cleaned)
        if not safety.passed:
            raise HTTPException(status_code=400, detail=f"消息未通过内容安全审核：{safety.reason}")

    now = utc_now()
    msg = ChatMessage(
        conversation_id=conv.id,
        sender_id=sender_id,
        receiver_id=receiver_id,
        msg_type=msg_type,
        content=cleaned,
        is_read=False,
        created_at=now,
    )
    db.add(msg)

    conv.last_message_preview = "[图片]" if msg_type == "image" else cleaned[:60]
    conv.last_message_at = now
    if receiver_id == conv.user_a_id:
        conv.user_a_unread += 1
    else:
        conv.user_b_unread += 1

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
