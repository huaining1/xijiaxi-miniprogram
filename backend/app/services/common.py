import json
from datetime import datetime
from typing import Any

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.security import utc_now
from app.models.social import Notification, UserRelation
from app.models.user import User, UserProfile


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


def serialize_profile(user: User, profile: UserProfile, include_private: bool = False) -> dict[str, Any]:
    photos = []
    try:
        photos = json.loads(profile.photos_json or "[]")
    except json.JSONDecodeError:
        photos = []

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
        "bio": profile.bio,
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
    if include_private:
        data["phone"] = user.phone
        data["role"] = user.role
        data["vip_expire_at"] = user.vip_expire_at.isoformat() if user.vip_expire_at else None
        data["profile_audit_remark"] = profile.profile_audit_remark
    return data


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
        content=content,
        related_id=related_id,
    )
    db.add(notif)
    return notif


def serialize_dt(dt: datetime | None) -> str | None:
    return dt.isoformat() if dt else None
