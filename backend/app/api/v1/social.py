import json
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user
from app.core.external import check_text_safety
from app.core.security import utc_now
from app.models.social import (
    ChatMessage,
    Conversation,
    MatchRequest,
    Notification,
    UserRelation,
    UserReport,
)
from app.models.user import User, UserProfile
from app.schemas import (
    ChatSendRequest,
    MatchCreateRequest,
    MatchRespondRequest,
    ReportCreateRequest,
)
from app.services.chat import (
    get_or_create_conversation,
    mark_conversation_read,
    send_chat_message,
    serialize_message,
)
from app.services.common import (
    create_notification,
    is_blocked_between,
    is_vip_active,
    serialize_profile,
)
from app.ws.manager import ws_manager

router = APIRouter(tags=["A-10/A-11/A-13/A-17 牵线、聊天、消息与关系"])

FREE_DAILY_MATCH_LIMIT = 3
VIP_DAILY_MATCH_LIMIT = 30


# ---------- A-10 牵线发起 ----------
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

    safety = check_text_safety(payload.greeting)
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

    today_start = datetime.combine(utc_now().date(), datetime.min.time())
    today_count = (
        db.query(func.count(MatchRequest.id))
        .filter(MatchRequest.from_user_id == current_user.id, MatchRequest.created_at >= today_start)
        .scalar()
        or 0
    )
    limit = VIP_DAILY_MATCH_LIMIT if is_vip_active(current_user) else FREE_DAILY_MATCH_LIMIT
    if today_count >= limit:
        raise HTTPException(
            status_code=403,
            detail=f"今日牵线次数已达上限（{limit}次），开通 VIP 可享每日 {VIP_DAILY_MATCH_LIMIT} 次牵线特权",
        )

    req = MatchRequest(
        from_user_id=current_user.id,
        to_user_id=target.id,
        greeting=payload.greeting.strip(),
        status="pending",
    )
    db.add(req)
    db.flush()

    my_profile = db.query(UserProfile).filter(UserProfile.user_id == current_user.id).first()
    sender_name = my_profile.nickname if my_profile else f"用户{current_user.id}"
    create_notification(
        db,
        user_id=target.id,
        category="match",
        title="收到新的牵线申请",
        content=f"「{sender_name}」向您发起了牵线：{req.greeting}",
        related_id=req.id,
    )
    db.commit()
    db.refresh(req)

    await ws_manager.send_to_user(
        target.id,
        {
            "type": "match_request",
            "data": {"id": req.id, "from_user_id": current_user.id, "greeting": req.greeting},
        },
    )
    return {
        "id": req.id,
        "to_user_id": req.to_user_id,
        "status": req.status,
        "greeting": req.greeting,
        "created_at": req.created_at.isoformat(),
    }


def _enrich_match_requests(db: Session, rows: list[MatchRequest], peer_attr: str) -> list[dict]:
    peer_ids = {getattr(r, peer_attr) for r in rows}
    users = {u.id: u for u in db.query(User).filter(User.id.in_(peer_ids)).all()} if peer_ids else {}
    profiles = (
        {p.user_id: p for p in db.query(UserProfile).filter(UserProfile.user_id.in_(peer_ids)).all()}
        if peer_ids
        else {}
    )
    items = []
    for r in rows:
        pid = getattr(r, peer_attr)
        peer_profile = serialize_profile(users[pid], profiles[pid]) if pid in users and pid in profiles else None
        items.append(
            {
                "id": r.id,
                "from_user_id": r.from_user_id,
                "to_user_id": r.to_user_id,
                "greeting": r.greeting,
                "status": r.status,
                "created_at": r.created_at.isoformat(),
                "handled_at": r.handled_at.isoformat() if r.handled_at else None,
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
    return {"items": _enrich_match_requests(db, rows, "from_user_id")}


@router.get("/matches/sent")
def list_sent_matches(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = (
        db.query(MatchRequest)
        .filter(MatchRequest.from_user_id == current_user.id)
        .order_by(MatchRequest.id.desc())
        .limit(50)
        .all()
    )
    return {"items": _enrich_match_requests(db, rows, "to_user_id")}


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

    req.handled_at = utc_now()
    conversation_id = None

    if payload.action == "accept":
        req.status = "accepted"
        conv, created = get_or_create_conversation(db, req.from_user_id, req.to_user_id)
        conversation_id = conv.id
        if created:
            sys_msg = ChatMessage(
                conversation_id=conv.id,
                sender_id=req.from_user_id,
                receiver_id=req.to_user_id,
                msg_type="system",
                content="牵线成功！双方已建立沟通会话，开始聊聊吧～",
                is_read=True,
            )
            db.add(sys_msg)
            conv.last_message_preview = sys_msg.content
            conv.last_message_at = utc_now()
        create_notification(
            db,
            user_id=req.from_user_id,
            category="match",
            title="牵线已同意",
            content="对方已同意您的牵线申请，快去消息中心开启对话吧！",
            related_id=conv.id,
        )
    else:
        req.status = "rejected"
        create_notification(
            db,
            user_id=req.from_user_id,
            category="match",
            title="牵线结果通知",
            content="对方暂未接受此次牵线，继续去发现更多有缘人吧。",
            related_id=req.id,
        )

    db.commit()
    return {"id": req.id, "status": req.status, "conversation_id": conversation_id}


# ---------- A-11 文字聊天 REST（配合 /ws/chat 实时推送） ----------
@router.get("/chat/conversations")
def list_conversations(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    convs = (
        db.query(Conversation)
        .filter(
            or_(Conversation.user_a_id == current_user.id, Conversation.user_b_id == current_user.id)
        )
        .order_by(Conversation.last_message_at.desc())
        .all()
    )
    peer_ids = [
        c.user_b_id if c.user_a_id == current_user.id else c.user_a_id for c in convs
    ]
    users = {u.id: u for u in db.query(User).filter(User.id.in_(peer_ids)).all()} if peer_ids else {}
    profiles = (
        {p.user_id: p for p in db.query(UserProfile).filter(UserProfile.user_id.in_(peer_ids)).all()}
        if peer_ids
        else {}
    )
    items = []
    for c in convs:
        pid = c.user_b_id if c.user_a_id == current_user.id else c.user_a_id
        unread = c.user_a_unread if c.user_a_id == current_user.id else c.user_b_unread
        peer = serialize_profile(users[pid], profiles[pid]) if pid in users and pid in profiles else None
        items.append(
            {
                "id": c.id,
                "peer_user_id": pid,
                "peer": peer,
                "last_message_preview": c.last_message_preview,
                "last_message_at": c.last_message_at.isoformat(),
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

    query = db.query(ChatMessage).filter(ChatMessage.conversation_id == conversation_id)
    if after_id > 0:
        rows = query.filter(ChatMessage.id > after_id).order_by(ChatMessage.id.asc()).limit(limit).all()
    else:
        rows = list(reversed(query.order_by(ChatMessage.id.desc()).limit(limit).all()))
    return {"items": [serialize_message(m) for m in rows]}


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


# ---------- A-13 消息中心 ----------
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


# ---------- A-17 关注、拉黑与举报 ----------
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
    return {"items": [serialize_profile(u, p) for u, p in rows]}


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
        # 拉黑时自动取消关注
        db.query(UserRelation).filter(
            UserRelation.user_id == current_user.id,
            UserRelation.target_user_id == target_user_id,
            UserRelation.relation_type == "follow",
        ).delete()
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
    ).delete()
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
    return {"items": [serialize_profile(u, p) for u, p in rows]}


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
