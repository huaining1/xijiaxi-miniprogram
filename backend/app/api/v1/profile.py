import json

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.deps import get_current_user
from app.core.external import check_image_safety, msg_sec_check, validate_cn_id_card
from app.core.security import hash_id_card, mask_id_card
from app.core.storage import save_private_image, save_uploaded_image
from app.models.social import MatchRequest, UserRelation
from app.models.user import RealnameVerification, User, UserProfile
from app.schemas import ProfileUpdateRequest, RealnameSubmitRequest
from app.services.common import (
    calc_profile_completeness,
    create_notification,
    is_blocked_between,
    serialize_profile,
)

router = APIRouter(tags=["A-02/A-18/A-19 个人资料、主页与实名认证"])

SNAPSHOT_SKIP = {"id", "user_id", "created_at", "updated_at"}


def _clean_private_path(path: str) -> str:
    cleaned = (path or "").replace("\\", "/").strip()
    if not cleaned:
        return ""
    parts = cleaned.split("/")
    if cleaned.startswith("/") or ":" in cleaned or any(part == ".." for part in parts):
        raise HTTPException(status_code=400, detail="非法的证件照路径")
    return cleaned


@router.get("/profile/me")
def get_my_profile(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    profile = db.query(UserProfile).filter(UserProfile.user_id == current_user.id).first()
    if not profile:
        raise HTTPException(status_code=404, detail="个人资料不存在")
    return serialize_profile(current_user, profile, include_private=True)


@router.put("/profile/me")
def update_my_profile(
    payload: ProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = db.query(UserProfile).filter(UserProfile.user_id == current_user.id).first()
    if not profile:
        profile = UserProfile(user_id=current_user.id)
        db.add(profile)
        db.flush()

    for txt in (payload.nickname, payload.bio, payload.pref_desc, payload.occupation):
        if txt:
            safety = msg_sec_check(txt)
            if not safety.passed:
                raise HTTPException(status_code=400, detail=f"资料内容未通过安全检测：{safety.reason}")

    update_data = payload.model_dump(exclude_unset=True)
    if "photos" in update_data:
        photos = update_data["photos"] or []
        if len(photos) > 9:
            raise HTTPException(status_code=400, detail="最多上传 9 张生活照")

    if profile.profile_audit_status == "approved" and current_user.role != "admin":
        snapshot: dict = {}
        if profile.pending_profile_json:
            try:
                loaded = json.loads(profile.pending_profile_json)
                if isinstance(loaded, dict):
                    snapshot = loaded
            except json.JSONDecodeError:
                snapshot = {}
        if "photos" in update_data:
            snapshot["photos"] = update_data.pop("photos") or []
        for key, val in update_data.items():
            snapshot[key] = val
        if snapshot:
            profile.pending_profile_json = json.dumps(snapshot, ensure_ascii=False)
            profile.has_pending_edit = True
    else:
        if "photos" in update_data:
            photos = update_data.pop("photos") or []
            profile.photos_json = json.dumps(photos, ensure_ascii=False)
        for key, val in update_data.items():
            if key in SNAPSHOT_SKIP:
                continue
            setattr(profile, key, val)
        profile.completeness_score = calc_profile_completeness(profile)
        if current_user.role != "admin":
            profile.profile_audit_status = "pending"
            profile.profile_audit_remark = ""

    db.commit()
    db.refresh(profile)
    return serialize_profile(current_user, profile, include_private=True)


@router.get("/users/{user_id}/profile")
def get_user_public_profile(
    user_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    target_user = db.get(User, user_id)
    if not target_user or target_user.status != "active":
        raise HTTPException(status_code=404, detail="用户不存在或已注销")
    if target_user.id != current_user.id and is_blocked_between(db, current_user.id, target_user.id):
        raise HTTPException(status_code=403, detail="由于拉黑设置，无法查看对方主页")

    profile = db.query(UserProfile).filter(UserProfile.user_id == target_user.id).first()
    if not profile:
        raise HTTPException(status_code=404, detail="用户资料不完整")

    is_self = target_user.id == current_user.id
    data = serialize_profile(target_user, profile, include_private=is_self, viewer=current_user)
    is_following = (
        db.query(UserRelation.id)
        .filter(
            UserRelation.user_id == current_user.id,
            UserRelation.target_user_id == target_user.id,
            UserRelation.relation_type == "follow",
        )
        .first()
        is not None
    )
    match_req = (
        db.query(MatchRequest)
        .filter(
            (
                (MatchRequest.from_user_id == current_user.id)
                & (MatchRequest.to_user_id == target_user.id)
            )
            | (
                (MatchRequest.from_user_id == target_user.id)
                & (MatchRequest.to_user_id == current_user.id)
            )
        )
        .order_by(MatchRequest.id.desc())
        .first()
    )
    data["is_following"] = is_following
    data["match_status"] = match_req.status if match_req else "none"
    return data


@router.post("/verification/realname")
def submit_realname_verification(
    payload: RealnameSubmitRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = db.query(UserProfile).filter(UserProfile.user_id == current_user.id).first()
    if profile and profile.is_realname_verified:
        raise HTTPException(status_code=400, detail="您已完成实名认证，无需重复提交")

    settings = get_settings()
    if not settings.MOCK_EXTERNAL_SERVICES and not validate_cn_id_card(payload.id_card):
        raise HTTPException(status_code=400, detail="身份证号格式不正确，请检查后重试")

    id_hash = hash_id_card(payload.id_card)
    dup = (
        db.query(RealnameVerification)
        .filter(
            RealnameVerification.id_card_hash == id_hash,
            RealnameVerification.user_id != current_user.id,
            RealnameVerification.status == "approved",
        )
        .first()
    )
    if dup:
        raise HTTPException(status_code=400, detail="该身份证号已绑定其他账号")

    pending = (
        db.query(RealnameVerification)
        .filter(
            RealnameVerification.user_id == current_user.id,
            RealnameVerification.status == "pending",
        )
        .first()
    )
    if pending:
        raise HTTPException(status_code=400, detail="您已有审核中的实名认证申请，请耐心等待")

    record = RealnameVerification(
        user_id=current_user.id,
        real_name=payload.real_name.strip(),
        id_card_masked=mask_id_card(payload.id_card),
        id_card_hash=id_hash,
        private_image_path=_clean_private_path(payload.private_image_path),
        status="pending",
        provider="mock" if settings.MOCK_EXTERNAL_SERVICES else "third_party",
    )
    db.add(record)
    create_notification(
        db,
        user_id=current_user.id,
        category="audit",
        title="实名认证已提交",
        content="您的实名认证申请已进入人工审核队列，通常在 24 小时内完成。",
    )
    db.commit()
    db.refresh(record)
    return {
        "id": record.id,
        "real_name": record.real_name,
        "id_card_masked": record.id_card_masked,
        "private_image_path": record.private_image_path,
        "status": record.status,
        "created_at": record.created_at.isoformat(),
    }


@router.get("/verification/realname")
def get_realname_status(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    latest = (
        db.query(RealnameVerification)
        .filter(RealnameVerification.user_id == current_user.id)
        .order_by(RealnameVerification.id.desc())
        .first()
    )
    if not latest:
        return {"status": "unsubmitted"}
    return {
        "id": latest.id,
        "real_name": latest.real_name,
        "id_card_masked": latest.id_card_masked,
        "status": latest.status,
        "remark": latest.remark,
        "has_image": bool(latest.private_image_path),
        "created_at": latest.created_at.isoformat(),
    }


@router.post("/uploads/image")
async def upload_image(
    subdir: str = "photos",
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
):
    safety = check_image_safety(file.filename or "")
    if not safety.passed:
        raise HTTPException(status_code=400, detail=safety.reason or "图片未通过安全检测")
    safe_subdir = subdir if subdir in ("avatars", "photos", "chat") else "photos"
    relative_url = await save_uploaded_image(file, subdir=safe_subdir)
    return {"url": relative_url}


@router.post("/uploads/private-idcard")
async def upload_private_idcard(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
):
    safety = check_image_safety(file.filename or "")
    if not safety.passed:
        raise HTTPException(status_code=400, detail=safety.reason or "图片未通过安全检测")
    relative_path = await save_private_image(file, subdir="idcards")
    return {"private_image_path": relative_path}
