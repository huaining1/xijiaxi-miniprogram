from datetime import datetime

from fastapi import HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.security import utc_now
from app.models.commerce import MatchQuotaLog, UserMatchPack
from app.models.user import User
from app.services.common import is_vip_active


def daily_match_limit(user: User) -> int:
    if is_vip_active(user) and user.vip_level >= 2:
        return 50
    if is_vip_active(user) and user.vip_level >= 1:
        return 25
    return 3


def _today_start() -> datetime:
    return datetime.combine(utc_now().date(), datetime.min.time())


def _usable_packs(db: Session, user_id: int) -> list[UserMatchPack]:
    now = utc_now()
    return (
        db.query(UserMatchPack)
        .filter(
            UserMatchPack.user_id == user_id,
            UserMatchPack.status == "active",
            UserMatchPack.remaining_count > 0,
            UserMatchPack.expire_at > now,
        )
        .order_by(UserMatchPack.expire_at.asc(), UserMatchPack.id.asc())
        .all()
    )


def _daily_used(db: Session, user_id: int) -> int:
    used = (
        db.query(func.count(MatchQuotaLog.id))
        .filter(
            MatchQuotaLog.user_id == user_id,
            MatchQuotaLog.action == "consume",
            MatchQuotaLog.source == "daily",
            MatchQuotaLog.created_at >= _today_start(),
        )
        .scalar()
        or 0
    )
    return int(used)


def get_quota_snapshot(db: Session, user: User) -> dict:
    limit = daily_match_limit(user)
    used = _daily_used(db, user.id)
    daily_remaining = max(0, limit - used)
    packs = _usable_packs(db, user.id)
    pack_remaining = sum(p.remaining_count for p in packs)
    bonus = int(user.bonus_match_quota or 0)
    if daily_remaining > 0:
        next_source = "daily"
    elif bonus > 0:
        next_source = "bonus"
    elif pack_remaining > 0:
        next_source = "pack"
    else:
        next_source = "none"

    recent_rows = (
        db.query(MatchQuotaLog)
        .filter(MatchQuotaLog.user_id == user.id, MatchQuotaLog.action == "consume")
        .order_by(MatchQuotaLog.id.desc())
        .limit(20)
        .all()
    )
    return {
        "daily_limit": limit,
        "daily_used": used,
        "daily_remaining": daily_remaining,
        "bonus_remaining": bonus,
        "pack_remaining": pack_remaining,
        "total_remaining": daily_remaining + bonus + pack_remaining,
        "next_consume_source": next_source,
        "is_vip": is_vip_active(user),
        "vip_level": user.vip_level if is_vip_active(user) else 0,
        "recent_consume_sources": [row.source for row in reversed(recent_rows)],
        "packs": [
            {
                "id": p.id,
                "order_no": p.order_no,
                "total_count": p.total_count,
                "remaining_count": p.remaining_count,
                "expire_at": p.expire_at.isoformat(),
                "status": p.status,
            }
            for p in packs
        ],
    }


def consume_match_quota(db: Session, user: User) -> MatchQuotaLog:
    """扣减顺序：当日免费/VIP 额度 -> 注册赠送 -> 最先到期的牵线次卡。"""
    limit = daily_match_limit(user)
    used = _daily_used(db, user.id)
    source = ""
    pack_id = None
    remark = ""

    if used < limit:
        source = "daily"
        remark = "当日免费/会员牵线额度"
    elif int(user.bonus_match_quota or 0) > 0:
        user.bonus_match_quota = int(user.bonus_match_quota) - 1
        source = "bonus"
        remark = "注册赠送牵线额度"
    else:
        packs = _usable_packs(db, user.id)
        if not packs:
            raise HTTPException(status_code=403, detail="牵线次数不足，请开通会员或购买牵线次卡")
        pack = packs[0]
        pack.remaining_count -= 1
        if pack.remaining_count <= 0:
            pack.remaining_count = 0
            pack.status = "exhausted"
        source = "pack"
        pack_id = pack.id
        remark = "牵线次卡"

    log = MatchQuotaLog(
        user_id=user.id,
        action="consume",
        source=source,
        delta=-1,
        pack_id=pack_id,
        remark=remark,
    )
    db.add(log)
    db.flush()
    return log
