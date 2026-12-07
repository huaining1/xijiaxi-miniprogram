from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user
from app.core.external import check_text_safety, exchange_wx_code
from app.core.security import create_access_token, hash_password, utc_now, verify_password
from app.models.commerce import InviteRelation, Matchmaker
from app.models.user import User, UserProfile
from app.schemas import LoginRequest, RegisterRequest, TokenResponse, WxLoginRequest
from app.services.commerce import bind_invite_relation
from app.services.common import calc_profile_completeness, serialize_profile

router = APIRouter(prefix="/auth", tags=["A-01 注册与登录"])


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    exists = db.query(User).filter(User.phone == payload.phone.strip()).first()
    if exists:
        raise HTTPException(status_code=400, detail="该手机号已注册，请直接登录")

    safety = check_text_safety(payload.nickname)
    if not safety.passed:
        raise HTTPException(status_code=400, detail=f"昵称不合规：{safety.reason}")

    user = User(
        phone=payload.phone.strip(),
        password_hash=hash_password(payload.password),
        role="user",
        status="active",
    )
    db.add(user)
    db.flush()

    profile = UserProfile(
        user_id=user.id,
        nickname=payload.nickname.strip(),
        gender=payload.gender,
        profile_audit_status="pending",
    )
    profile.completeness_score = calc_profile_completeness(profile)
    db.add(profile)

    if payload.invite_code:
        bind_invite_relation(db, user.id, payload.invite_code, channel=payload.channel, strict=False)

    db.commit()
    token = create_access_token(user.id, role=user.role)
    return TokenResponse(access_token=token, user_id=user.id, role=user.role, is_new_user=True)


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.phone == payload.phone.strip()).first()
    if not user or not user.password_hash or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="手机号或密码错误")
    if user.status != "active":
        raise HTTPException(status_code=403, detail="账号已被禁用，请联系客服")

    user.last_active_at = utc_now()
    db.commit()
    token = create_access_token(user.id, role=user.role)
    return TokenResponse(access_token=token, user_id=user.id, role=user.role, is_new_user=False)


@router.post("/wx-login", response_model=TokenResponse)
async def wx_login(payload: WxLoginRequest, db: Session = Depends(get_db)):
    try:
        openid, unionid = await exchange_wx_code(payload.code)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    user = db.query(User).filter(User.wx_openid == openid).first()
    is_new_user = False
    if not user:
        is_new_user = True
        user = User(
            wx_openid=openid,
            wx_unionid=unionid,
            role="user",
            status="active",
        )
        db.add(user)
        db.flush()

        profile = UserProfile(
            user_id=user.id,
            nickname=(payload.nickname or f"喜友{user.id}").strip(),
            gender=payload.gender or "female",
            profile_audit_status="pending",
        )
        profile.completeness_score = calc_profile_completeness(profile)
        db.add(profile)

        if payload.invite_code:
            bind_invite_relation(db, user.id, payload.invite_code, channel=payload.channel, strict=False)
    else:
        if user.status != "active":
            raise HTTPException(status_code=403, detail="账号已被禁用")
        user.last_active_at = utc_now()
        if payload.invite_code:
            bind_invite_relation(db, user.id, payload.invite_code, channel=payload.channel, strict=False)

    db.commit()
    token = create_access_token(user.id, role=user.role)
    return TokenResponse(access_token=token, user_id=user.id, role=user.role, is_new_user=is_new_user)


@router.get("/me")
def get_me(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    profile = db.query(UserProfile).filter(UserProfile.user_id == current_user.id).first()
    if not profile:
        profile = UserProfile(user_id=current_user.id, nickname=f"喜友{current_user.id}")
        db.add(profile)
        db.commit()
        db.refresh(profile)

    mm = db.query(Matchmaker).filter(Matchmaker.user_id == current_user.id).first()
    invite_rel = db.query(InviteRelation).filter(InviteRelation.invitee_user_id == current_user.id).first()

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
    return data
