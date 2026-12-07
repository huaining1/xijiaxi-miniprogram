from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.deps import get_approved_matchmaker, get_current_user
from app.core.external import build_miniprogram_url_link, generate_qr_data_url
from app.core.security import generate_code, utc_now
from app.models.commerce import CommissionLedger, InviteRelation, Matchmaker, Withdrawal
from app.models.user import User, UserProfile
from app.schemas import BindInviteRequest, MatchmakerApplyRequest, WithdrawalCreateRequest
from app.services.commerce import (
    bind_invite_relation,
    compute_commission_summary,
    create_withdrawal_request,
    matchmaker_progress,
)
from app.services.common import create_notification, is_vip_active

router = APIRouter(prefix="/matchmaker", tags=["板块二 · 当婚介"])

LEVEL_NAMES = {1: "热心红娘", 2: "线上红娘合伙人", 3: "实体店服务红娘合伙人"}


def _gen_unique_invite_code(db: Session) -> str:
    for _ in range(10):
        code = generate_code("XX", 6)
        if not db.query(Matchmaker.id).filter(Matchmaker.invite_code == code).first():
            return code
    return generate_code("XX", 8)


def _protect_status(rel: InviteRelation) -> str:
    if rel.status == "active" and rel.expire_at and rel.expire_at > utc_now():
        return "active"
    return "expired"


@router.post("/apply")
def apply_matchmaker(
    payload: MatchmakerApplyRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    existing = db.query(Matchmaker).filter(Matchmaker.user_id == current_user.id).first()
    if existing:
        if existing.status == "approved":
            raise HTTPException(status_code=400, detail="您已是认证红娘，无需重复申请")
        if existing.status == "pending":
            raise HTTPException(status_code=400, detail="您的入驻申请正在审核中")
        existing.real_name = payload.real_name.strip()
        existing.wechat_id = payload.wechat_id.strip()
        existing.city = payload.city.strip()
        existing.intro = payload.intro.strip()
        existing.status = "pending"
        existing.audit_remark = ""
        db.commit()
        db.refresh(existing)
        mm = existing
    else:
        mm = Matchmaker(
            user_id=current_user.id,
            invite_code=_gen_unique_invite_code(db),
            level=1,
            commission_rate=Decimal("0.1000"),
            status="pending",
            real_name=payload.real_name.strip(),
            wechat_id=payload.wechat_id.strip(),
            city=payload.city.strip(),
            intro=payload.intro.strip(),
        )
        db.add(mm)
        create_notification(
            db,
            user_id=current_user.id,
            category="audit",
            title="红娘入驻申请已提交",
            content="您的「热心红娘」入驻申请已提交，平台将在审核通过后为您开通专属推广与分佣权益。",
        )
        db.commit()
        db.refresh(mm)

    return {
        "id": mm.id,
        "status": mm.status,
        "level": mm.level,
        "level_name": LEVEL_NAMES.get(mm.level, "热心红娘"),
        "invite_code": mm.invite_code,
        "commission_rate": float(mm.commission_rate),
    }


@router.get("/me")
def get_my_matchmaker_status(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    mm = db.query(Matchmaker).filter(Matchmaker.user_id == current_user.id).first()
    if not mm:
        return {"applied": False, "status": "none"}

    invitee_count = db.query(InviteRelation).filter(InviteRelation.inviter_matchmaker_id == mm.id).count()
    summary = compute_commission_summary(db, mm.id) if mm.status == "approved" else None
    data = {
        "applied": True,
        "id": mm.id,
        "status": mm.status,
        "level": mm.level,
        "level_name": LEVEL_NAMES.get(mm.level, "热心红娘"),
        "commission_rate": float(mm.commission_rate),
        "invite_code": mm.invite_code,
        "real_name": mm.real_name,
        "wechat_id": mm.wechat_id,
        "city": mm.city,
        "intro": mm.intro,
        "audit_remark": mm.audit_remark,
        "invitee_count": invitee_count,
        "summary": {k: float(v) for k, v in summary.items()} if summary else None,
        "approved_at": mm.approved_at.isoformat() if mm.approved_at else None,
    }
    if mm.status == "approved":
        data.update(matchmaker_progress(db, mm))
    return data


@router.get("/promo")
def get_promo_tools(mm: Matchmaker = Depends(get_approved_matchmaker)):
    settings = get_settings()
    h5_link = f"{settings.PROMO_H5_BASE_URL.rstrip('/')}/promo?invite_code={mm.invite_code}&channel=h5"
    mp_path = f"pages/auth/login?invite_code={mm.invite_code}&channel=qrcode"
    return {
        "invite_code": mm.invite_code,
        "level_name": LEVEL_NAMES.get(mm.level, "热心红娘"),
        "commission_rate_percent": int(Decimal(mm.commission_rate) * 100),
        "promo_link": h5_link,
        "h5_link": h5_link,
        "url_link": build_miniprogram_url_link(mm.invite_code),
        "miniprogram_path": mp_path,
        "qrcode_data_url": generate_qr_data_url(h5_link),
    }


@router.post("/bind-invite")
def bind_invite_code(
    payload: BindInviteRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rel = bind_invite_relation(
        db=db,
        invitee_user_id=current_user.id,
        invite_code=payload.invite_code,
        channel=payload.channel,
        strict=True,
    )
    db.commit()
    return {
        "bound": True,
        "inviter_matchmaker_id": rel.inviter_matchmaker_id if rel else None,
        "channel": rel.channel if rel else payload.channel,
        "expire_at": rel.expire_at.isoformat() if rel and rel.expire_at else None,
    }


@router.get("/invitees")
def list_my_invitees(
    mm: Matchmaker = Depends(get_approved_matchmaker),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(InviteRelation, User, UserProfile)
        .join(User, InviteRelation.invitee_user_id == User.id)
        .outerjoin(UserProfile, UserProfile.user_id == User.id)
        .filter(InviteRelation.inviter_matchmaker_id == mm.id)
        .order_by(InviteRelation.id.desc())
        .all()
    )
    return {
        "total": len(rows),
        "items": [
            {
                "user_id": user.id,
                "nickname": profile.nickname if profile else f"用户{user.id}",
                "gender": profile.gender if profile else "",
                "city": profile.city if profile else "",
                "is_realname_verified": bool(profile.is_realname_verified) if profile else False,
                "is_vip": is_vip_active(user),
                "channel": rel.channel,
                "status": rel.status,
                "protect_status": _protect_status(rel),
                "bound_at": rel.created_at.isoformat(),
                "expire_at": rel.expire_at.isoformat() if rel.expire_at else None,
            }
            for rel, user, profile in rows
        ],
    }


@router.get("/commissions")
def list_my_commissions(
    mm: Matchmaker = Depends(get_approved_matchmaker),
    db: Session = Depends(get_db),
):
    summary = compute_commission_summary(db, mm.id)
    ledgers = (
        db.query(CommissionLedger)
        .filter(CommissionLedger.matchmaker_id == mm.id)
        .order_by(CommissionLedger.id.desc())
        .limit(100)
        .all()
    )
    return {
        "summary": {k: float(v) for k, v in summary.items()},
        "items": [
            {
                "id": item.id,
                "order_no": item.order_no,
                "order_type": item.order_type,
                "buyer_user_id": item.buyer_user_id,
                "order_amount": float(item.order_amount),
                "commission_rate": float(item.commission_rate),
                "commission_amount": float(item.commission_amount),
                "level_type": item.level_type,
                "status": item.status,
                "freeze_until": item.freeze_until.isoformat(),
                "settled_at": item.settled_at.isoformat() if item.settled_at else None,
                "created_at": item.created_at.isoformat(),
            }
            for item in ledgers
        ],
    }


@router.post("/withdrawals")
def apply_withdrawal(
    payload: WithdrawalCreateRequest,
    mm: Matchmaker = Depends(get_approved_matchmaker),
    db: Session = Depends(get_db),
):
    wd = create_withdrawal_request(
        db=db,
        matchmaker=mm,
        amount=payload.amount,
        channel=payload.channel,
        account_info=payload.account_info,
        receive_qr_url=payload.receive_qr_url,
    )
    return {
        "id": wd.id,
        "withdraw_no": wd.withdraw_no,
        "amount": float(wd.amount),
        "channel": wd.channel,
        "receive_qr_url": wd.receive_qr_url,
        "status": wd.status,
        "created_at": wd.created_at.isoformat(),
    }


@router.get("/withdrawals")
def list_my_withdrawals(
    mm: Matchmaker = Depends(get_approved_matchmaker),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(Withdrawal)
        .filter(Withdrawal.matchmaker_id == mm.id)
        .order_by(Withdrawal.id.desc())
        .limit(50)
        .all()
    )
    return {
        "items": [
            {
                "id": row.id,
                "withdraw_no": row.withdraw_no,
                "amount": float(row.amount),
                "channel": row.channel,
                "account_info": row.account_info,
                "receive_qr_url": row.receive_qr_url,
                "payout_proof_url": row.payout_proof_url,
                "status": row.status,
                "audit_remark": row.audit_remark,
                "paid_at": row.paid_at.isoformat() if row.paid_at else None,
                "created_at": row.created_at.isoformat(),
            }
            for row in rows
        ]
    }
