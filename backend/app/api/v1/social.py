import json

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user
from app.core.external import msg_sec_check
from app.core.security import utc_now
from app.models.social import (
    Conversation,
    MatchRequest,
    Notification,
    UserRelation,
    UserReport,
    UserSubscribeQuota,
)
from app.models.user import User, UserProfile
from app.schemas import (
    ChatSendRequest,
    MatchCreateRequest,
    MatchRespondRequest,
    ReportCreateRequest,
    SubscribeQuotaRequest,
)
from app.services.chat import (
    find_conversation,
    get_or_create_conversation,
    mark_conversation_read,
    send_chat_message,
    serialize_message,
)
from app.services.common import (
    assert_match_eligible,
    assert_target_eligible,
    create_notification,
    is_blocked_between,
    serialize_profile,
)
from app.services.quota import consume_match_quota, get_quota_snapshot
from app.services.subscribe import add_subscribe_quota, list_subscribe_quotas
from app.ws.manager import ws_manager

router = APIRouter(tags=["A-10/A-11/A-13/A-17 牵线、聊天、消息与关系"])


def _restore_conversation_status(db: Session, conv: Conversation) -> None:
    match = (
        db.query(MatchRequest)
        .filter(
            or_(
                (MatchRequest.from_user_id == conv.user_a_id) & (MatchRequest.to_user_id == conv.user_b_id),
                (MatchRequest.from_user_id == conv.user_b_id) & (MatchRequest.to_user_id == conv.user_a_id),
            )
        )
        .order_by(MatchRequest.id.desc())
        .first()
    )
    if match and match.status == "accepted":
        conv.status = "active"
    elif match and match.status == "rejected":
        conv.status = "rejected"
    elif match and match.status == "pending":
        conv.status = "pending_reply"
    else:
        conv.status = "active"


@router.get("/matches/quota")
def get_match_quota(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return get_quota_snapshot(db, current_user)


@router.post("/matches/request")
async def create_match_request(
    payload: MatchCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.to_user_id == current_user.id:
        raise HTTPException(status_code=400, detail="不能向自己发起牵线")

    target = db.get(User, payload.to_user_id)
    if not target or target.status != "active":
        raise HTTPException(status_code=404, detail="目标用户不存在")
    if is_blocked_between(db, current_user.id, target.id):
        raise HTTPException(status_code=403, detail="因拉黑关系，无法发起牵线")

    assert_match_eligible(db, current_user)
    assert_target_eligible(db, target)

    greeting = payload.greeting.strip()
    safety = msg_sec_check(greeting)
    if not safety.passed:
        raise HTTPException(status_code=400, detail=f"打招呼内容不合规：{safety.reason}")

    existing_pending = (
        db.query(MatchRequest)
        .filter(
            MatchRequest.from_user_id == current_user.id,
            MatchRequest.to_user_id == target.id,
            MatchRequest.status.in_(["pending", "accepted"]),
        )
        .first()
    )
    if existing_pending:
        raise HTTPException(status_code=400, detail="已向对方发起过牵线或已牵线成功")

    conv, created = get_or_create_conversation(
        db,
        current_user.id,
        target.id,
        initiator_id=current_user.id,
        status="pending_reply",
    )
    if not created:
        if conv.status in ("pending_reply", "active"):
            raise HTTPException(status_code=400, detail="已向对方发起过牵线或已在畅聊中")
        if conv.status == "blocked":
            raise HTTPException(status_code=403, detail="因拉黑关系，无法发起牵线")
        conv.status = "pending_reply"
        conv.initiator_id = current_user.id
        conv.initiator_msg_count = 0
    else:
        conv.status = "pending_reply"
        conv.initiator_id = current_user.id
        conv.initiator_msg_count = 0

    log = consume_match_quota(db, current_user)
    req = MatchRequest(
        from_user_id=current_user.id,
        to_user_id=target.id,
        greeting=greeting,
        status="pending",
    )
    db.add(req)
    db.flush()
    log.match_request_id = req.id

    my_profile = db.query(UserProfile).filter(UserProfile.user_id == current_user.id).first()
    sender_name = my_profile.nickname if my_profile else f"用户{current_user.id}"
    create_notification(
        db,
        user_id=target.id,
        category="match",
        title="收到新的牵线申请",
        content=f"「{sender_name}」向您发起了牵线：{greeting}",
        related_id=req.id,
    )

    msg = await send_chat_message(
        db=db,
        conversation_id=conv.id,
        sender_id=current_user.id,
        msg_type="text",
        content=greeting,
    )
    db.refresh(conv)
    await ws_manager.send_to_user(
        target.id,
        {
            "type": "match_request",
            "data": {
                "id": req.id,
                "from_user_id": current_user.id,
                "greeting": greeting,
                "conversation_id": conv.id,
            },
        },
    )
    return {
        "id": req.id,
        "to_user_id": req.to_user_id,
        "status": req.status,
        "greeting": req.greeting,
        "conversation_id": conv.id,
        "conversation_status": conv.status,
        "initiator_msg_count": conv.initiator_msg_count,
        "message_id": msg.id,
        "created_at": req.created_at.isoformat(),
    }


def _enrich_match_requests(db: Session, rows: list[MatchRequest], peer_attr: str, viewer: User) -> list[dict]:
    peer_ids = {getattr(r, peer_attr) for r in rows}
    users = {u.id: u for u in db.query(User).filter(User.id.in_(peer_ids)).all()} if peer_ids else {}
    profiles = (
        {p.user_id: p for p in db.query(UserProfile).filter(UserProfile.user_id.in_(peer_ids)).all()}
        if peer_ids
        else {}
    )
    items = []
    for row in rows:
        pid = getattr(row, peer_attr)
        peer_profile = serialize_profile(users[pid], profiles[pid], viewer=viewer) if pid in users and pid in profiles else None
        conv = find_conversation(db, row.from_user_id, row.to_user_id)
        items.append(
            {
                "id": row.id,
                "from_user_id": row.from_user_id,
                "to_user_id": row.to_user_id,
                "greeting": row.greeting,
                "status": row.status,
                "created_at": row.created_at.isoformat(),
                "handled_at": row.handled_at.isoformat() if row.handled_at else None,
                "conversation_id": conv.id if conv else None,
                "conversation_status": conv.status if conv else None,
                "peer": peer_profile,
            }
        )
    return items


@router.get("/matches/received")
def list_received_matches(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = (
        db.query(MatchRequest)
        .filter(MatchRequest.to_user_id == current_user.id)
        .order_by(MatchRequest.id.desc())
        .limit(50)
        .all()
    )
    return {"items": _enrich_match_requests(db, rows, "from_user_id", current_user)}


@router.get("/matches/sent")
def list_sent_matches(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = (
        db.query(MatchRequest)
        .filter(MatchRequest.from_user_id == current_user.id)
        .order_by(MatchRequest.id.desc())
        .limit(50)
        .all()
    )
    return {"items": _enrich_match_requests(db, rows, "to_user_id", current_user)}


@router.post("/matches/{match_id}/respond")
async def respond_match_request(
    match_id: int,
    payload: MatchRespondRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    req = db.get(MatchRequest, match_id)
    if not req or req.to_user_id != current_user.id:
        raise HTTPException(status_code=404, detail="牵线记录不存在")
    if req.status != "pending":
        raise HTTPException(status_code=400, detail="该牵线已处理")

    assert_match_eligible(db, current_user)
    req.handled_at = utc_now()
    conv = find_conversation(db, req.from_user_id, req.to_user_id)

    if payload.action == "accept":
        if conv is None:
            conv, _created = get_or_create_conversation(
                db,
                req.from_user_id,
                req.to_user_id,
                initiator_id=req.from_user_id,
                status="active",
            )
        conv.status = "active"
        req.status = "accepted"
        create_notification(
            db,
            user_id=req.from_user_id,
            category="match",
            title="牵线已同意",
            content="对方已同意您的牵线申请，现在可以免费畅聊。",
            related_id=conv.id,
        )
        await send_chat_message(
            db=db,
            conversation_id=conv.id,
            sender_id=current_user.id,
            msg_type="text",
            content="我同意了你的牵线，我们开始聊天吧～",
        )
        db.refresh(conv)
        return {"id": req.id, "status": req.status, "conversation_id": conv.id, "conversation_status": conv.status}

    req.status = "rejected"
    if conv:
        conv.status = "rejected"
    create_notification(
        db,
        user_id=req.from_user_id,
        category="match",
        title="牵线结果通知",
        content="对方暂未接受此次牵线，继续去发现更多有缘人吧。",
        related_id=req.id,
    )
    db.commit()
    return {
        "id": req.id,
        "status": req.status,
        "conversation_id": conv.id if conv else None,
        "conversation_status": conv.status if conv else None,
    }


@router.get("/chat/conversations")
def list_conversations(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    convs = (
        db.query(Conversation)
        .filter(or_(Conversation.user_a_id == current_user.id, Conversation.user_b_id == current_user.id))
        .order_by(Conversation.last_message_at.desc())
        .all()
    )
    peer_ids = [c.user_b_id if c.user_a_id == current_user.id else c.user_a_id for c in convs]
    users = {u.id: u for u in db.query(User).filter(User.id.in_(peer_ids)).all()} if peer_ids else {}
    profiles = (
        {p.user_id: p for p in db.query(UserProfile).filter(UserProfile.user_id.in_(peer_ids)).all()}
        if peer_ids
        else {}
    )
    items = []
    for conv in convs:
        pid = conv.user_b_id if conv.user_a_id == current_user.id else conv.user_a_id
        unread = conv.user_a_unread if conv.user_a_id == current_user.id else conv.user_b_unread
        peer = serialize_profile(users[pid], profiles[pid], viewer=current_user) if pid in users and pid in profiles else None
        items.append(
            {
                "id": conv.id,
                "peer_user_id": pid,
                "peer": peer,
                "status": conv.status,
                "initiator_id": conv.initiator_id,
                "initiator_msg_count": conv.initiator_msg_count,
                "last_message_preview": conv.last_message_preview,
                "last_message_at": conv.last_message_at.isoformat(),
                "unread_count": unread,
            }
        )
    return {"items": items}


@router.get("/chat/conversations/{conversation_id}/messages")
def get_conversation_messages(
    conversation_id: int,
    after_id: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conv = db.get(Conversation, conversation_id)
    if not conv or current_user.id not in (conv.user_a_id, conv.user_b_id):
        raise HTTPException(status_code=404, detail="会话不存在或无权访问")

    from app.models.social import ChatMessage

    query = db.query(ChatMessage).filter(ChatMessage.conversation_id == conversation_id)
    if after_id > 0:
        rows = query.filter(ChatMessage.id > after_id).order_by(ChatMessage.id.asc()).limit(limit).all()
    else:
        rows = list(reversed(query.order_by(ChatMessage.id.desc()).limit(limit).all()))
    return {"conversation_status": conv.status, "items": [serialize_message(m) for m in rows]}


@router.post("/chat/conversations/{conversation_id}/messages")
async def post_chat_message(
    conversation_id: int,
    payload: ChatSendRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    msg = await send_chat_message(
        db=db,
        conversation_id=conversation_id,
        sender_id=current_user.id,
        msg_type=payload.msg_type,
        content=payload.content,
    )
    return serialize_message(msg)


@router.post("/chat/conversations/{conversation_id}/read")
async def read_conversation(
    conversation_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    updated = await mark_conversation_read(db, conversation_id, current_user.id)
    return {"marked_count": updated}


@router.get("/notifications")
def list_notifications(
    category: str | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(Notification).filter(Notification.user_id == current_user.id)
    if category:
        query = query.filter(Notification.category == category)
    rows = query.order_by(Notification.id.desc()).limit(50).all()
    return {
        "items": [
            {
                "id": n.id,
                "category": n.category,
                "title": n.title,
                "content": n.content,
                "related_id": n.related_id,
                "is_read": n.is_read,
                "created_at": n.created_at.isoformat(),
            }
            for n in rows
        ]
    }


@router.post("/notifications/read-all")
def read_all_notifications(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    updated = (
        db.query(Notification)
        .filter(Notification.user_id == current_user.id, Notification.is_read.is_(False))
        .update({Notification.is_read: True})
    )
    db.commit()
    return {"marked_count": updated}


def _quota_payload(row: UserSubscribeQuota) -> dict:
    return {
        "template_type": row.template_type,
        "remaining_count": row.remaining_count,
        "last_pushed_at": row.last_pushed_at.isoformat() if row.last_pushed_at else None,
    }


@router.get("/notifications/subscribe-quota")
def get_subscribe_quota(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = list_subscribe_quotas(db, current_user.id)
    return {"items": [_quota_payload(row) for row in rows]}


@router.post("/notifications/subscribe-quota")
def grant_subscribe_quota(
    payload: SubscribeQuotaRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = add_subscribe_quota(db, current_user.id, payload.template_type.strip(), payload.count)
    db.commit()
    db.refresh(row)
    return _quota_payload(row)


@router.get("/messages/summary")
def get_message_summary(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    unread_a = (
        db.query(func.coalesce(func.sum(Conversation.user_a_unread), 0))
        .filter(Conversation.user_a_id == current_user.id)
        .scalar()
        or 0
    )
    unread_b = (
        db.query(func.coalesce(func.sum(Conversation.user_b_unread), 0))
        .filter(Conversation.user_b_id == current_user.id)
        .scalar()
        or 0
    )
    pending_matches = (
        db.query(func.count(MatchRequest.id))
        .filter(MatchRequest.to_user_id == current_user.id, MatchRequest.status == "pending")
        .scalar()
        or 0
    )
    unread_notifs = (
        db.query(func.count(Notification.id))
        .filter(Notification.user_id == current_user.id, Notification.is_read.is_(False))
        .scalar()
        or 0
    )
    unread_chats = int(unread_a) + int(unread_b)
    return {
        "unread_chats": unread_chats,
        "pending_matches": int(pending_matches),
        "unread_notifications": int(unread_notifs),
        "total_badge": unread_chats + int(pending_matches) + int(unread_notifs),
    }


@router.post("/relations/follow/{target_user_id}")
def follow_user(
    target_user_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if target_user_id == current_user.id:
        raise HTTPException(status_code=400, detail="不能关注自己")
    if not db.get(User, target_user_id):
        raise HTTPException(status_code=404, detail="目标用户不存在")
    exists = (
        db.query(UserRelation)
        .filter(
            UserRelation.user_id == current_user.id,
            UserRelation.target_user_id == target_user_id,
            UserRelation.relation_type == "follow",
        )
        .first()
    )
    if not exists:
        db.add(UserRelation(user_id=current_user.id, target_user_id=target_user_id, relation_type="follow"))
        db.commit()
    return {"status": "following"}


@router.delete("/relations/follow/{target_user_id}")
def unfollow_user(
    target_user_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    db.query(UserRelation).filter(
        UserRelation.user_id == current_user.id,
        UserRelation.target_user_id == target_user_id,
        UserRelation.relation_type == "follow",
    ).delete()
    db.commit()
    return {"status": "unfollowed"}


@router.get("/relations/following")
def list_following(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = (
        db.query(User, UserProfile)
        .join(UserRelation, UserRelation.target_user_id == User.id)
        .join(UserProfile, UserProfile.user_id == User.id)
        .filter(UserRelation.user_id == current_user.id, UserRelation.relation_type == "follow")
        .all()
    )
    return {"items": [serialize_profile(u, p, viewer=current_user) for u, p in rows]}


@router.post("/relations/block/{target_user_id}")
def block_user(
    target_user_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if target_user_id == current_user.id:
        raise HTTPException(status_code=400, detail="不能拉黑自己")
    exists = (
        db.query(UserRelation)
        .filter(
            UserRelation.user_id == current_user.id,
            UserRelation.target_user_id == target_user_id,
            UserRelation.relation_type == "block",
        )
        .first()
    )
    if not exists:
        db.add(UserRelation(user_id=current_user.id, target_user_id=target_user_id, relation_type="block"))
        db.query(UserRelation).filter(
            UserRelation.user_id == current_user.id,
            UserRelation.target_user_id == target_user_id,
            UserRelation.relation_type == "follow",
        ).delete()
    conv = find_conversation(db, current_user.id, target_user_id)
    if conv:
        conv.status = "blocked"
    db.commit()
    return {"status": "blocked"}


@router.delete("/relations/block/{target_user_id}")
def unblock_user(
    target_user_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    db.query(UserRelation).filter(
        UserRelation.user_id == current_user.id,
        UserRelation.target_user_id == target_user_id,
        UserRelation.relation_type == "block",
    ).delete(synchronize_session=False)
    db.flush()
    conv = find_conversation(db, current_user.id, target_user_id)
    if conv and conv.status == "blocked" and not is_blocked_between(db, current_user.id, target_user_id):
        _restore_conversation_status(db, conv)
    db.commit()
    return {"status": "unblocked"}


@router.get("/relations/blocked")
def list_blocked(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = (
        db.query(User, UserProfile)
        .join(UserRelation, UserRelation.target_user_id == User.id)
        .join(UserProfile, UserProfile.user_id == User.id)
        .filter(UserRelation.user_id == current_user.id, UserRelation.relation_type == "block")
        .all()
    )
    return {"items": [serialize_profile(u, p, viewer=current_user) for u, p in rows]}


@router.post("/reports")
def create_report(
    payload: ReportCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.target_user_id == current_user.id:
        raise HTTPException(status_code=400, detail="不能举报自己")
    if not db.get(User, payload.target_user_id):
        raise HTTPException(status_code=404, detail="被举报用户不存在")

    report = UserReport(
        reporter_id=current_user.id,
        target_user_id=payload.target_user_id,
        reason=payload.reason.strip(),
        detail=payload.detail.strip(),
        evidence_urls_json=json.dumps(payload.evidence_urls, ensure_ascii=False),
        status="pending",
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return {"id": report.id, "status": report.status, "message": "举报已提交，平台将尽快核实处理"}
