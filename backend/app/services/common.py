import json
from datetime import datetime
from decimal import Decimal
from typing import Any

from fastapi import HTTPException
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.security import utc_now
from app.models.commerce import SystemConfig
from app.models.social import Notification, UserRelation
from app.models.user import User, UserProfile

VIP_LOCKED_BASE = (
    "income_range",
    "housing_status",
    "car_status",
    "occupation",
    "pref_desc",
    "last_active_at",
)


def calc_age(birth_year: int | None) -> int | None:
    if not birth_year:
        return None
    return utc_now().year - birth_year


def is_vip_active(user: User) -> bool:
    if user.vip_level <= 0 or not user.vip_expire_at:
        return False
    return user.vip_expire_at > utc_now()


def calc_profile_completeness(profile: UserProfile) -> int:
    fields = [
        profile.nickname,
        profile.gender,
        profile.birth_year,
        profile.height_cm,
        profile.city,
        profile.education,
        profile.occupation,
        profile.income_range,
        profile.bio,
        profile.avatar_url,
    ]
    filled = sum(1 for item in fields if item not in (None, "", 0))
    return min(100, int((filled / len(fields)) * 100))


def _load_photos(profile: UserProfile) -> list:
    try:
        photos = json.loads(profile.photos_json or "[]")
    except json.JSONDecodeError:
        photos = []
    return photos if isinstance(photos, list) else []


def _load_pending(profile: UserProfile) -> dict | None:
    if not profile.pending_profile_json:
        return None
    try:
        data = json.loads(profile.pending_profile_json)
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None


def serialize_profile(
    user: User,
    profile: UserProfile,
    include_private: bool = False,
    viewer: User | None = None,
) -> dict[str, Any]:
    photos = _load_photos(profile)
    full_bio = profile.bio or ""
    data: dict[str, Any] = {
        "user_id": user.id,
        "nickname": profile.nickname,
        "gender": profile.gender,
        "birth_year": profile.birth_year,
        "age": calc_age(profile.birth_year),
        "height_cm": profile.height_cm,
        "city": profile.city,
        "district": profile.district,
        "education": profile.education,
        "occupation": profile.occupation,
        "income_range": profile.income_range,
        "marital_status": profile.marital_status,
        "housing_status": profile.housing_status,
        "car_status": profile.car_status,
        "bio": full_bio,
        "avatar_url": profile.avatar_url,
        "photos": photos,
        "pref_age_min": profile.pref_age_min,
        "pref_age_max": profile.pref_age_max,
        "pref_height_min": profile.pref_height_min,
        "pref_city": profile.pref_city,
        "pref_education": profile.pref_education,
        "pref_desc": profile.pref_desc,
        "profile_audit_status": profile.profile_audit_status,
        "is_realname_verified": profile.is_realname_verified,
        "is_video_ai_verified": profile.is_video_ai_verified,
        "completeness_score": profile.completeness_score,
        "is_vip": is_vip_active(user),
        "vip_level": user.vip_level if is_vip_active(user) else 0,
        "last_active_at": user.last_active_at.isoformat() if user.last_active_at else None,
    }

    should_mask = False
    if not include_private and (viewer is None or viewer.id != user.id):
        should_mask = not (viewer is not None and is_vip_active(viewer))

    locked: list[str] = []
    if should_mask:
        locked = list(VIP_LOCKED_BASE)
        for field in ("income_range", "housing_status", "car_status", "occupation", "pref_desc"):
            data[field] = ""
        data["last_active_at"] = None
        if len(full_bio) > 60:
            data["bio"] = full_bio[:60]
            locked.append("bio")
        if len(photos) > 1:
            data["photos"] = photos[:1]
            locked.append("photos")
    data["vip_locked_fields"] = locked

    if include_private:
        data["phone"] = user.phone
        data["role"] = user.role
        data["status"] = user.status
        data["vip_expire_at"] = user.vip_expire_at.isoformat() if user.vip_expire_at else None
        data["profile_audit_remark"] = profile.profile_audit_remark
        data["bonus_match_quota"] = user.bonus_match_quota
        data["agreed_terms_at"] = user.agreed_terms_at.isoformat() if user.agreed_terms_at else None
        data["deactivated_at"] = user.deactivated_at.isoformat() if user.deactivated_at else None
        data["has_pending_edit"] = bool(profile.has_pending_edit)
        data["pending_profile"] = _load_pending(profile) if profile.has_pending_edit else None
    return data


def assert_match_eligible(db: Session, user: User) -> UserProfile:
    profile = db.query(UserProfile).filter(UserProfile.user_id == user.id).first()
    if not profile or profile.profile_audit_status != "approved" or not profile.is_realname_verified:
        raise HTTPException(status_code=403, detail="请先完成资料审核与实名认证后，才能发起牵线或聊天")
    return profile


def assert_target_eligible(db: Session, user: User) -> UserProfile:
    profile = db.query(UserProfile).filter(UserProfile.user_id == user.id).first()
    if not profile or profile.profile_audit_status != "approved" or not profile.is_realname_verified:
        raise HTTPException(status_code=403, detail="对方尚未完成资料审核与实名认证，暂时无法牵线")
    return profile


def merge_pending_profile(profile: UserProfile) -> None:
    pending = _load_pending(profile) or {}
    photos = pending.pop("photos", None)
    if photos is not None:
        if not isinstance(photos, list):
            photos = []
        profile.photos_json = json.dumps(photos[:9], ensure_ascii=False)
    for key, value in pending.items():
        if key in {"id", "user_id", "created_at", "updated_at", "profile_audit_status", "is_realname_verified"}:
            continue
        if hasattr(profile, key):
            setattr(profile, key, value)
    profile.pending_profile_json = None
    profile.has_pending_edit = False
    profile.profile_audit_status = "approved"
    profile.completeness_score = calc_profile_completeness(profile)


def is_blocked_between(db: Session, user_id_1: int, user_id_2: int) -> bool:
    hit = (
        db.query(UserRelation.id)
        .filter(
            UserRelation.relation_type == "block",
            or_(
                (UserRelation.user_id == user_id_1) & (UserRelation.target_user_id == user_id_2),
                (UserRelation.user_id == user_id_2) & (UserRelation.target_user_id == user_id_1),
            ),
        )
        .first()
    )
    return hit is not None


def get_blocked_user_ids(db: Session, user_id: int) -> set[int]:
    rows = (
        db.query(UserRelation.user_id, UserRelation.target_user_id)
        .filter(
            UserRelation.relation_type == "block",
            or_(UserRelation.user_id == user_id, UserRelation.target_user_id == user_id),
        )
        .all()
    )
    blocked: set[int] = set()
    for uid, tid in rows:
        if uid != user_id:
            blocked.add(uid)
        if tid != user_id:
            blocked.add(tid)
    return blocked


def create_notification(
    db: Session,
    user_id: int,
    category: str,
    title: str,
    content: str,
    related_id: int | None = None,
) -> Notification:
    notif = Notification(
        user_id=user_id,
        category=category,
        title=title,
        content=content[:500],
        related_id=related_id,
    )
    db.add(notif)
    return notif


def serialize_dt(dt: datetime | None) -> str | None:
    return dt.isoformat() if dt else None


def get_config_value(db: Session, key: str, default: str | None = None) -> str | None:
    row = db.query(SystemConfig).filter(SystemConfig.key == key).first()
    if not row:
        return default
    return row.value


def get_config_bool(db: Session, key: str, default: bool = False) -> bool:
    raw = get_config_value(db, key, None)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def get_config_int(db: Session, key: str, default: int) -> int:
    raw = get_config_value(db, key, None)
    if raw is None or raw == "":
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def get_config_decimal(db: Session, key: str, default: Decimal) -> Decimal:
    raw = get_config_value(db, key, None)
    if not raw:
        return default
    try:
        return Decimal(raw)
    except Exception:
        return default


def set_config_value(db: Session, key: str, value: str) -> SystemConfig:
    row = db.query(SystemConfig).filter(SystemConfig.key == key).first()
    if not row:
        row = SystemConfig(key=key, value=value)
        db.add(row)
    else:
        row.value = value
    row.updated_at = utc_now()
    return row
