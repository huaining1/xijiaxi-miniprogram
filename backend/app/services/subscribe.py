from datetime import timedelta

from sqlalchemy.orm import Session

from app.core.external import push_subscribe_message
from app.core.security import utc_now
from app.models.social import UserSubscribeQuota
from app.models.user import User
from app.services.common import create_notification
from app.ws.manager import ws_manager

OFFLINE_TEMPLATE = "offline_remind"
PUSH_TITLE = "您收到一条新的牵线/聊天消息"


def add_subscribe_quota(db: Session, user_id: int, template_type: str, count: int) -> UserSubscribeQuota:
    row = (
        db.query(UserSubscribeQuota)
        .filter(
            UserSubscribeQuota.user_id == user_id,
            UserSubscribeQuota.template_type == template_type,
        )
        .first()
    )
    if not row:
        row = UserSubscribeQuota(user_id=user_id, template_type=template_type, remaining_count=0)
        db.add(row)
        db.flush()
    row.remaining_count = int(row.remaining_count or 0) + count
    return row


def list_subscribe_quotas(db: Session, user_id: int) -> list[UserSubscribeQuota]:
    return (
        db.query(UserSubscribeQuota)
        .filter(UserSubscribeQuota.user_id == user_id)
        .order_by(UserSubscribeQuota.id.asc())
        .all()
    )


def maybe_push_offline_subscribe(
    db: Session,
    receiver: User,
    *,
    content: str,
    related_id: int | None = None,
    template_type: str = OFFLINE_TEMPLATE,
) -> bool:
    """对方不在线、额度大于 0 且距上次推送不少于 5 分钟时，消耗 1 次并下发订阅消息。"""
    if ws_manager.is_online(receiver.id):
        return False
    row = (
        db.query(UserSubscribeQuota)
        .filter(
            UserSubscribeQuota.user_id == receiver.id,
            UserSubscribeQuota.template_type == template_type,
        )
        .first()
    )
    if not row or int(row.remaining_count or 0) <= 0:
        return False
    now = utc_now()
    if row.last_pushed_at and now - row.last_pushed_at < timedelta(minutes=5):
        return False

    preview = (content or PUSH_TITLE)[:40]
    try:
        result = push_subscribe_message(
            openid=receiver.wx_openid or "",
            template_type=template_type,
            page="pages/message/index",
            data={"thing1": PUSH_TITLE, "thing2": preview},
        )
    except Exception:
        return False
    if not result.get("mocked") and result.get("errcode") not in (0, None):
        return False

    row.remaining_count = int(row.remaining_count) - 1
    row.last_pushed_at = now
    create_notification(
        db,
        user_id=receiver.id,
        category="subscribe",
        title=PUSH_TITLE,
        content=preview,
        related_id=related_id,
    )
    return True
