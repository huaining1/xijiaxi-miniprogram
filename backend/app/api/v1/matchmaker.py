from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.deps import get_approved_matchmaker, get_current_user
from app.core.external import generate_qr_data_url
from app.core.security import generate_code
from app.models.commerce import (
    CommissionLedger,
    InviteRelation,
    Matchmaker,
    Withdrawal,
)
from app.models.user import User, UserProfile
from app.schemas import BindInviteRequest, MatchmakerApplyRequest, WithdrawalCreateRequest
from app.services.commerce import (
    bind_invite_relation,
    compute_commission_summary,
    create_withdrawal_request,
)
from app.services.common import create_notification, is_vip_active

router = APIRouter(prefix="/matchmaker", tags=["板块二 · 当婚介 (B-01/B-05/B-07/B-08/B-09/B-11/B-12)"])

LEVEL_NAMES = {
    1: "热心红娘",
    2: "线上红娘合伙人",
    3: "实体店服务红娘合伙人",
}


def _gen_unique_invite_code(db: Session) -> str:
    for _ in range(10):
        code = generate_code("XX", 6)
        if not db.query(Matchmaker.id).filter(Matchmaker.invite_code == code).first():
            return code
    return generate_code("XX", 8)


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
        # 被驳回后允许重新提交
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
            commission_rate=Decimal("0.1500"),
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
    }


@router.get("/me")
def get_my_matchmaker_status(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    mm = db.query(Matchmaker).filter(Matchmaker.user_id == current_user.id).first()
    if not mm:
        return {"applied": False, "status": "none"}

    invitee_count = (
        db.query(InviteRelation)
        .filter(InviteRelation.inviter_matchmaker_id == mm.id)
        .count()
    )
    summary = compute_commission_summary(db, mm.id) if mm.status == "approved" else None
    return {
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


@router.get("/promo")
def get_promo_tools(mm: Matchmaker = Depends(get_approved_matchmaker)):
    """B-05 专属推广链接 + B-07 专属推广二维码。"""
    settings = get_settings()
    h5_link = f"{settings.PROMO_H5_BASE_URL.rstrip('/')}/#/pages/auth/login?invite_code={mm.invite_code}&channel=link"
    mp_path = f"pages/auth/login?invite_code={mm.invite_code}&channel=qrcode"
    qr_target = f"{settings.PROMO_H5_BASE_URL.rstrip('/')}/#/pages/auth/login?invite_code={mm.invite_code}&channel=qrcode"
    return {
        "invite_code": mm.invite_code,
        "level_name": LEVEL_NAMES.get(mm.level, "热心红娘"),
        "commission_rate_percent": int(Decimal(mm.commission_rate) * 100),
        "promo_link": h5_link,
        "miniprogram_path": mp_path,
        "qrcode_data_url": generate_qr_data_url(qr_target),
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
        "channel": payload.channel,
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
                "user_id": u.id,
                "nickname": p.nickname if p else f"用户{u.id}",
                "gender": p.gender if p else "",
                "city": p.city if p else "",
                "is_realname_verified": bool(p.is_realname_verified) if p else False,
                "is_vip": is_vip_active(u),
                "channel": rel.channel,
                "bound_at": rel.created_at.isoformat(),
            }
            for rel, u, p in rows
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
                "id": l.id,
                "order_no": l.order_no,
                "order_type": l.order_type,
                "buyer_user_id": l.buyer_user_id,
                "order_amount": float(l.order_amount),
                "commission_rate": float(l.commission_rate),
                "commission_amount": float(l.commission_amount),
                "level_type": l.level_type,
                "status": l.status,
                "freeze_until": l.freeze_until.isoformat(),
                "settled_at": l.settled_at.isoformat() if l.settled_at else None,
                "created_at": l.created_at.isoformat(),
            }
            for l in ledgers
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
    )
    return {
        "id": wd.id,
        "withdraw_no": wd.withdraw_no,
        "amount": float(wd.amount),
        "channel": wd.channel,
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
                "id": w.id,
                "withdraw_no": w.withdraw_no,
                "amount": float(w.amount),
                "channel": w.channel,
                "account_info": w.account_info,
                "status": w.status,
                "audit_remark": w.audit_remark,
                "paid_at": w.paid_at.isoformat() if w.paid_at else None,
                "created_at": w.created_at.isoformat(),
            }
            for w in rows
        ]
    }
