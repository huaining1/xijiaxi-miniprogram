from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user, get_optional_user
from app.core.security import utc_now
from app.models.user import User, UserProfile
from app.services.common import calc_age, get_blocked_user_ids, is_vip_active, serialize_profile

router = APIRouter(prefix="/discovery", tags=["A-05/A-06 发现与匹配"])


def _score_candidate(me: UserProfile | None, candidate: UserProfile, candidate_user: User) -> tuple[int, list[str]]:
    """双向择偶契合 + 同城 + 实名 + VIP 曝光 + 完整度 + 活跃。"""
    score = 40 if me else 50
    reasons: list[str] = []

    if me and me.gender != candidate.gender:
        score += 15

    cand_age = calc_age(candidate.birth_year)
    if me and cand_age and me.pref_age_min <= cand_age <= me.pref_age_max:
        score += 12
        reasons.append("年龄契合")

    if me and candidate.height_cm and candidate.height_cm >= me.pref_height_min:
        score += 8
        reasons.append("身高符合")

    if me:
        my_age = calc_age(me.birth_year)
        if my_age and candidate.pref_age_min <= my_age <= candidate.pref_age_max:
            score += 6
            reasons.append("双向年龄契合")
        if me.height_cm and me.height_cm >= (candidate.pref_height_min or 0):
            score += 4

    target_city = (me.pref_city or me.city) if me else ""
    if target_city and candidate.city and target_city in candidate.city:
        score += 10
        reasons.append("同城优先")

    if me and me.pref_education and candidate.education == me.pref_education:
        score += 5
        reasons.append("学历匹配")

    if candidate.is_realname_verified:
        score += 6
        reasons.append("已实名认证")

    if is_vip_active(candidate_user):
        score += 8
        reasons.append("会员优先曝光")

    score += int(candidate.completeness_score * 0.04)

    if candidate_user.last_active_at:
        hours_ago = (utc_now() - candidate_user.last_active_at).total_seconds() / 3600
        if hours_ago <= 72:
            reasons.append("近期活跃")

    return min(99, score), reasons[:3]


def _candidate_query(db: Session, excluded_ids: set[int]):
    query = (
        db.query(User, UserProfile)
        .join(UserProfile, User.id == UserProfile.user_id)
        .filter(
            User.status == "active",
            User.role == "user",
            UserProfile.profile_audit_status == "approved",
        )
    )
    if excluded_ids:
        query = query.filter(~User.id.in_(excluded_ids))
    return query


@router.get("/recommend")
def get_recommended_users(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=12, ge=1, le=50),
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    my_profile = None
    excluded_ids: set[int] = set()
    if current_user:
        my_profile = db.query(UserProfile).filter(UserProfile.user_id == current_user.id).first()
        excluded_ids = get_blocked_user_ids(db, current_user.id) | {current_user.id}

    query = _candidate_query(db, excluded_ids)
    if my_profile and my_profile.gender in ("male", "female"):
        opposite = "male" if my_profile.gender == "female" else "female"
        query = query.filter(UserProfile.gender == opposite)

    candidates = query.order_by(User.last_active_at.desc()).limit(200).all()
    scored = []
    for cand_user, cand_profile in candidates:
        match_score, reasons = _score_candidate(my_profile, cand_profile, cand_user)
        item = serialize_profile(cand_user, cand_profile, viewer=current_user)
        item["match_score"] = match_score
        item["match_reasons"] = reasons
        scored.append(item)

    scored.sort(key=lambda x: (x["match_score"], x["completeness_score"]), reverse=True)
    start = (page - 1) * page_size
    return {
        "total": len(scored),
        "page": page,
        "page_size": page_size,
        "guest": current_user is None,
        "items": scored[start : start + page_size],
    }


@router.get("/filter")
def filter_users(
    gender: str | None = Query(default=None),
    city: str | None = Query(default=None),
    age_min: int | None = Query(default=None, ge=18, le=80),
    age_max: int | None = Query(default=None, ge=18, le=80),
    height_min: int | None = Query(default=None, ge=130, le=230),
    height_max: int | None = Query(default=None, ge=130, le=230),
    education: str | None = Query(default=None),
    verified_only: bool = Query(default=False),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=12, ge=1, le=50),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    excluded_ids = get_blocked_user_ids(db, current_user.id) | {current_user.id}
    query = _candidate_query(db, excluded_ids)

    now_year = utc_now().year
    if gender in ("male", "female"):
        query = query.filter(UserProfile.gender == gender)
    if city:
        query = query.filter(UserProfile.city.contains(city.strip()))
    if age_min is not None:
        query = query.filter(UserProfile.birth_year <= now_year - age_min)
    if age_max is not None:
        query = query.filter(UserProfile.birth_year >= now_year - age_max)
    if height_min is not None:
        query = query.filter(UserProfile.height_cm >= height_min)
    if height_max is not None:
        query = query.filter(UserProfile.height_cm <= height_max)
    if education:
        query = query.filter(UserProfile.education == education.strip())
    if verified_only:
        query = query.filter(UserProfile.is_realname_verified.is_(True))

    total = query.count()
    rows = (
        query.order_by(UserProfile.is_realname_verified.desc(), User.last_active_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [serialize_profile(u, p, viewer=current_user) for u, p in rows],
    }
