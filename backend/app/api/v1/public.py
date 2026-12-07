from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.external import build_miniprogram_url_link, generate_qr_data_url
from app.models.commerce import Matchmaker
from app.models.user import User, UserProfile
from app.services.common import get_config_bool, get_config_int, get_config_value, serialize_profile

router = APIRouter(prefix="/public", tags=["游客与 H5 引流"])

LEVEL_NAMES = {1: "热心红娘", 2: "线上红娘合伙人", 3: "实体店服务红娘合伙人"}


@router.get("/config")
def public_config(db: Session = Depends(get_db)):
    settings = get_settings()
    return {
        "app_name": settings.APP_NAME,
        "audit_mode": get_config_bool(db, "audit_mode", False),
        "mock_external_services": settings.MOCK_EXTERNAL_SERVICES,
        "min_withdrawal_amount": get_config_value(db, "min_withdrawal_amount", "50.00"),
        "invite_protect_days": get_config_int(db, "invite_protect_days", 90),
        "commission_freeze_days": get_config_int(db, "commission_freeze_days", settings.COMMISSION_FREEZE_DAYS),
        "user_service_agreement": get_config_value(db, "user_service_agreement", "") or "",
        "privacy_policy": get_config_value(db, "privacy_policy", "") or "",
    }


@router.get("/promo-preview")
def promo_preview(invite_code: str = Query(..., min_length=4, max_length=24), db: Session = Depends(get_db)):
    code = invite_code.strip().upper()
    mm = (
        db.query(Matchmaker)
        .filter(Matchmaker.invite_code == code, Matchmaker.status == "approved")
        .first()
    )
    if not mm:
        raise HTTPException(status_code=404, detail="邀请码无效或红娘未通过审核")

    settings = get_settings()
    h5_link = f"{settings.PROMO_H5_BASE_URL.rstrip('/')}/promo?invite_code={mm.invite_code}&channel=h5"
    url_link = build_miniprogram_url_link(mm.invite_code)
    query = (
        db.query(User, UserProfile)
        .join(UserProfile, User.id == UserProfile.user_id)
        .filter(
            User.status == "active",
            User.role == "user",
            User.id != mm.user_id,
            UserProfile.profile_audit_status == "approved",
        )
    )
    if mm.city:
        query = query.filter(UserProfile.city.contains(mm.city))
    rows = query.order_by(UserProfile.completeness_score.desc(), User.last_active_at.desc()).limit(8).all()
    return {
        "invite_code": mm.invite_code,
        "h5_link": h5_link,
        "url_link": url_link,
        "miniprogram_path": f"pages/auth/login?invite_code={mm.invite_code}&channel=h5",
        "qrcode_data_url": generate_qr_data_url(h5_link),
        "matchmaker": {
            "id": mm.id,
            "real_name": mm.real_name,
            "city": mm.city,
            "intro": mm.intro,
            "wechat_id": mm.wechat_id,
            "level": mm.level,
            "level_name": LEVEL_NAMES.get(mm.level, "热心红娘"),
            "invite_code": mm.invite_code,
        },
        "guests": [serialize_profile(user, profile, viewer=None) for user, profile in rows],
    }
