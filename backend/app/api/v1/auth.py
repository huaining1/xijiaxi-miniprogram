from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user
from app.core.external import exchange_wx_code, msg_sec_check
from app.core.security import create_access_token, hash_password, utc_now, verify_password
from app.models.user import User, UserProfile
from app.schemas import LoginRequest, RegisterRequest, TokenResponse, WxLoginRequest
from app.services.commerce import bind_invite_relation, get_effective_invite
from app.services.common import calc_profile_completeness, serialize_profile
from app.models.commerce import Matchmaker

router = APIRouter(prefix="/auth", tags=["A-01 注册与登录"])


def _ensure_terms(agreed: bool) -> None:
    if agreed is not True:
        raise HTTPException(status_code=400, detail="请先阅读并同意《用户服务协议》和《隐私政策》")


def _new_profile(user: User, nickname: str, gender: str) -> UserProfile:
    profile = UserProfile(
        user_id=user.id,
        nickname=nickname.strip() or f"喜友{user.id}",
        gender=gender,
        profile_audit_status="pending",
    )
    profile.completeness_score = calc_profile_completeness(profile)
    return profile


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    _ensure_terms(payload.agreed_terms)
    phone = payload.phone.strip()
    exists = db.query(User).filter(User.phone == phone).first()
    if exists:
        raise HTTPException(status_code=400, detail="该手机号已注册，请直接登录")

    safety = msg_sec_check(payload.nickname)
    if not safety.passed:
        raise HTTPException(status_code=400, detail=f"昵称不合规：{safety.reason}")

    now = utc_now()
    user = User(
        phone=phone,
        password_hash=hash_password(payload.password),
        role="user",
        status="active",
        bonus_match_quota=3,
        agreed_terms_at=now,
    )
    db.add(user)
    db.flush()
    db.add(_new_profile(user, payload.nickname, payload.gender))

    if payload.invite_code:
        bind_invite_relation(db, user.id, payload.invite_code, channel=payload.channel, strict=False)

    db.commit()
    token = create_access_token(user.id, role=user.role)
    return TokenResponse(access_token=token, user_id=user.id, role=user.role, is_new_user=True)


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    _ensure_terms(payload.agreed_terms)
    user = db.query(User).filter(User.phone == payload.phone.strip()).first()
    if not user or not user.password_hash or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="手机号或密码错误")
    if user.status == "deactivated":
        raise HTTPException(status_code=403, detail="账号已注销")
    if user.status != "active":
        raise HTTPException(status_code=403, detail="账号已被禁用，请联系客服")

    user.last_active_at = utc_now()
    if not user.agreed_terms_at:
        user.agreed_terms_at = utc_now()
    db.commit()
    token = create_access_token(user.id, role=user.role)
    return TokenResponse(access_token=token, user_id=user.id, role=user.role, is_new_user=False)


@router.post("/wx-login", response_model=TokenResponse)
async def wx_login(payload: WxLoginRequest, db: Session = Depends(get_db)):
    _ensure_terms(payload.agreed_terms)
    try:
        openid, unionid = await exchange_wx_code(payload.code)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    user = db.query(User).filter(User.wx_openid == openid).first()
    is_new_user = False
    if not user:
        is_new_user = True
        now = utc_now()
        user = User(
            wx_openid=openid,
            wx_unionid=unionid,
            role="user",
            status="active",
            bonus_match_quota=3,
            agreed_terms_at=now,
        )
        db.add(user)
        db.flush()
        nickname = payload.nickname or f"喜友{user.id}"
        safety = msg_sec_check(nickname)
        if not safety.passed:
            raise HTTPException(status_code=400, detail=f"昵称不合规：{safety.reason}")
        db.add(_new_profile(user, nickname, payload.gender or "female"))
        if payload.invite_code:
            bind_invite_relation(db, user.id, payload.invite_code, channel=payload.channel, strict=False)
    else:
        if user.status == "deactivated":
            raise HTTPException(status_code=403, detail="账号已注销")
        if user.status != "active":
            raise HTTPException(status_code=403, detail="账号已被禁用")
        user.last_active_at = utc_now()
        if not user.agreed_terms_at:
            user.agreed_terms_at = utc_now()

    db.commit()
    token = create_access_token(user.id, role=user.role)
    return TokenResponse(access_token=token, user_id=user.id, role=user.role, is_new_user=is_new_user)


@router.post("/deactivate")
def deactivate_account(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    user = db.get(User, current_user.id)
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")
    now = utc_now()
    user.status = "deactivated"
    user.deactivated_at = now
    if user.phone:
        user.phone = f"d{user.id}"[:20]
    if user.wx_openid:
        user.wx_openid = f"deact_{user.id}"[:64]
    profile = db.query(UserProfile).filter(UserProfile.user_id == user.id).first()
    if profile:
        profile.nickname = "已注销用户"
        profile.bio = ""
        profile.avatar_url = ""
        profile.photos_json = "[]"
        profile.occupation = ""
        profile.income_range = ""
        profile.housing_status = ""
        profile.car_status = ""
        profile.pref_desc = ""
        profile.pending_profile_json = None
        profile.has_pending_edit = False
        profile.profile_audit_status = "rejected"
        profile.profile_audit_remark = "账号已注销"
    db.commit()
    return {"status": "deactivated", "message": "账号已注销，相关资料已脱敏并停止推荐曝光"}


@router.get("/me")
def get_me(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    profile = db.query(UserProfile).filter(UserProfile.user_id == current_user.id).first()
    if not profile:
        profile = UserProfile(user_id=current_user.id, nickname=f"喜友{current_user.id}")
        db.add(profile)
        db.commit()
        db.refresh(profile)

    mm = db.query(Matchmaker).filter(Matchmaker.user_id == current_user.id).first()
    invite_rel = get_effective_invite(db, current_user.id)
    data = serialize_profile(current_user, profile, include_private=True)
    data["matchmaker"] = (
        {
            "id": mm.id,
            "status": mm.status,
            "level": mm.level,
            "invite_code": mm.invite_code,
            "commission_rate": float(mm.commission_rate),
        }
        if mm
        else None
    )
    data["bound_inviter_matchmaker_id"] = invite_rel.inviter_matchmaker_id if invite_rel else None
    data["invite_expire_at"] = invite_rel.expire_at.isoformat() if invite_rel and invite_rel.expire_at else None
    return data
