import json
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.api.v1.store import serialize_plan
from app.core.database import get_db
from app.core.deps import get_current_admin
from app.core.security import utc_now
from app.core.storage import delete_private_file, resolve_private_file
from app.models.commerce import (
    CommissionLedger,
    CommissionTierConfig,
    InviteRelation,
    Matchmaker,
    Order,
    ProductPlan,
    SystemConfig,
    Withdrawal,
)
from app.models.social import UserReport
from app.models.user import AuditRecord, RealnameVerification, User, UserProfile
from app.schemas import (
    AuditDecisionRequest,
    MatchmakerAuditRequest,
    PlanCreateRequest,
    PlanUpdateRequest,
    RecalcMonthlyRequest,
    RefundRequest,
    ReportHandleRequest,
    SystemConfigUpdateRequest,
    TierUpdateRequest,
    WithdrawalAuditRequest,
)
from app.services.commerce import money, recalc_matchmaker_month, refund_paid_order
from app.services.common import create_notification, merge_pending_profile, serialize_profile, set_config_value
from app.ws.manager import ws_manager

router = APIRouter(prefix="/admin", tags=["运营管理后台"])


def _log_audit(db: Session, target_type: str, target_id: int, action: str, remark: str, operator_id: int) -> None:
    db.add(
        AuditRecord(
            target_type=target_type,
            target_id=target_id,
            action=action,
            remark=remark[:255],
            operator_id=operator_id,
        )
    )


@router.get("/dashboard")
def get_admin_dashboard(admin: User = Depends(get_current_admin), db: Session = Depends(get_db)):
    total_users = db.query(func.count(User.id)).filter(User.role == "user").scalar() or 0
    pending_profiles = (
        db.query(func.count(UserProfile.id))
        .join(User, User.id == UserProfile.user_id)
        .filter(
            User.role == "user",
            or_(UserProfile.profile_audit_status == "pending", UserProfile.has_pending_edit.is_(True)),
        )
        .scalar()
        or 0
    )
    pending_realnames = (
        db.query(func.count(RealnameVerification.id)).filter(RealnameVerification.status == "pending").scalar() or 0
    )
    pending_matchmakers = db.query(func.count(Matchmaker.id)).filter(Matchmaker.status == "pending").scalar() or 0
    approved_matchmakers = db.query(func.count(Matchmaker.id)).filter(Matchmaker.status == "approved").scalar() or 0

    def _revenue(order_type: str | None = None) -> Decimal:
        query = db.query(func.coalesce(func.sum(Order.amount), 0)).filter(Order.status == "paid")
        if order_type:
            query = query.filter(Order.order_type == order_type)
        return money(query.scalar())

    vip_revenue = _revenue("vip")
    pack_revenue = _revenue("match_pack")
    total_commission = money(
        db.query(func.coalesce(func.sum(CommissionLedger.commission_amount), 0))
        .filter(CommissionLedger.status != "reversed")
        .scalar()
    )
    pending_withdrawals = db.query(func.count(Withdrawal.id)).filter(Withdrawal.status == "pending").scalar() or 0
    pending_reports = db.query(func.count(UserReport.id)).filter(UserReport.status == "pending").scalar() or 0
    return {
        "total_users": int(total_users),
        "online_ws_users": ws_manager.online_count(),
        "pending_profiles": int(pending_profiles),
        "pending_realnames": int(pending_realnames),
        "pending_matchmakers": int(pending_matchmakers),
        "approved_matchmakers": int(approved_matchmakers),
        "total_vip_revenue": float(vip_revenue),
        "total_pack_revenue": float(pack_revenue),
        "total_revenue": float(money(vip_revenue + pack_revenue)),
        "total_commission": float(total_commission),
        "pending_withdrawals": int(pending_withdrawals),
        "pending_reports": int(pending_reports),
    }


@router.get("/audits/profiles")
def list_profile_audits(
    status: str = Query(default="pending"),
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    query = db.query(User, UserProfile).join(UserProfile, User.id == UserProfile.user_id).filter(User.role == "user")
    if status == "pending":
        query = query.filter(or_(UserProfile.profile_audit_status == "pending", UserProfile.has_pending_edit.is_(True)))
    elif status != "all":
        query = query.filter(UserProfile.profile_audit_status == status)
    rows = query.order_by(UserProfile.updated_at.desc()).limit(100).all()
    return {"items": [serialize_profile(user, profile, include_private=True) for user, profile in rows]}


@router.post("/audits/profiles/{user_id}")
def review_profile(
    user_id: int,
    payload: AuditDecisionRequest,
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    profile = db.query(UserProfile).filter(UserProfile.user_id == user_id).first()
    if not profile:
        raise HTTPException(status_code=404, detail="用户资料不存在")

    remark = payload.remark.strip()
    if profile.has_pending_edit:
        if payload.action == "approved":
            merge_pending_profile(profile)
            profile.profile_audit_remark = remark
            title = "资料修改已通过审核"
            content = "您提交的资料修改已通过审核，现已覆盖对外展示版本。"
        else:
            profile.pending_profile_json = None
            profile.has_pending_edit = False
            profile.profile_audit_remark = remark
            title = "资料修改未通过审核"
            content = f"本次资料修改未通过，将继续展示上一版已过审资料。原因：{remark or '请调整后重新提交'}。"
    else:
        profile.profile_audit_status = payload.action
        profile.profile_audit_remark = remark
        if payload.action == "approved":
            title = "个人资料审核通过"
            content = "您的个人资料已通过审核，现已展示在推荐与发现列表中。"
        else:
            title = "个人资料审核未通过"
            content = f"您的个人资料未通过审核，原因：{remark or '请补充真实清晰的资料后重新提交'}。"

    _log_audit(db, "profile", user_id, payload.action, remark, admin.id)
    create_notification(db, user_id=user_id, category="audit", title=title, content=content)
    db.commit()
    return {
        "user_id": user_id,
        "profile_audit_status": profile.profile_audit_status,
        "has_pending_edit": bool(profile.has_pending_edit),
    }


@router.get("/audits/realnames")
def list_realname_audits(
    status: str = Query(default="pending"),
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    query = db.query(RealnameVerification)
    if status != "all":
        query = query.filter(RealnameVerification.status == status)
    rows = query.order_by(RealnameVerification.id.desc()).limit(100).all()
    return {
        "items": [
            {
                "id": row.id,
                "user_id": row.user_id,
                "real_name": row.real_name,
                "id_card_masked": row.id_card_masked,
                "private_image_path": row.private_image_path,
                "has_image": bool(row.private_image_path),
                "status": row.status,
                "provider": row.provider,
                "remark": row.remark,
                "created_at": row.created_at.isoformat(),
            }
            for row in rows
        ]
    }


@router.get("/audits/realnames/{record_id}/image")
def stream_realname_image(
    record_id: int,
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    record = db.get(RealnameVerification, record_id)
    if not record or not record.private_image_path:
        raise HTTPException(status_code=404, detail="证件照不存在")
    target = resolve_private_file(record.private_image_path)
    if not target.exists() or not target.is_file():
        raise HTTPException(status_code=404, detail="证件照文件不存在")
    media = {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".webp": "image/webp",
    }.get(target.suffix.lower(), "application/octet-stream")
    return FileResponse(target, media_type=media, filename=f"idcard_{record_id}{target.suffix.lower()}")


@router.delete("/audits/realnames/{record_id}/image")
def delete_realname_image(
    record_id: int,
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    record = db.get(RealnameVerification, record_id)
    if not record or not record.private_image_path:
        raise HTTPException(status_code=404, detail="证件照不存在")
    delete_private_file(record.private_image_path)
    record.private_image_path = ""
    _log_audit(db, "realname_image", record.id, "deleted", "审核后清理证件原图", admin.id)
    db.commit()
    return {"id": record.id, "deleted": True}


@router.post("/audits/realnames/{record_id}")
def review_realname(
    record_id: int,
    payload: AuditDecisionRequest,
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    record = db.get(RealnameVerification, record_id)
    if not record:
        raise HTTPException(status_code=404, detail="实名记录不存在")

    record.status = payload.action
    record.remark = payload.remark.strip()
    record.reviewed_by = admin.id
    record.reviewed_at = utc_now()

    profile = db.query(UserProfile).filter(UserProfile.user_id == record.user_id).first()
    if profile and payload.action == "approved":
        profile.is_realname_verified = True

    _log_audit(db, "realname", record.id, payload.action, payload.remark.strip(), admin.id)
    create_notification(
        db,
        user_id=record.user_id,
        category="audit",
        title="实名认证审核通过" if payload.action == "approved" else "实名认证审核未通过",
        content=(
            "恭喜您已获得「已实名」认证徽章，将获得更高匹配推荐权重！"
            if payload.action == "approved"
            else f"实名认证未通过：{payload.remark or '证件信息不清晰或有误'}"
        ),
    )
    db.commit()
    return {"id": record.id, "status": record.status}


@router.get("/matchmakers")
def list_matchmakers(
    status: str = Query(default="all"),
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    query = db.query(Matchmaker)
    if status != "all":
        query = query.filter(Matchmaker.status == status)
    rows = query.order_by(Matchmaker.id.desc()).limit(100).all()
    items = []
    for mm in rows:
        invitees = db.query(InviteRelation).filter(InviteRelation.inviter_matchmaker_id == mm.id).count()
        items.append(
            {
                "id": mm.id,
                "user_id": mm.user_id,
                "invite_code": mm.invite_code,
                "level": mm.level,
                "commission_rate": float(mm.commission_rate),
                "status": mm.status,
                "real_name": mm.real_name,
                "wechat_id": mm.wechat_id,
                "city": mm.city,
                "intro": mm.intro,
                "audit_remark": mm.audit_remark,
                "invitee_count": invitees,
                "parent_matchmaker_id": mm.parent_matchmaker_id,
                "created_at": mm.created_at.isoformat(),
            }
        )
    return {"items": items}


@router.post("/matchmakers/{matchmaker_id}/review")
def review_matchmaker(
    matchmaker_id: int,
    payload: MatchmakerAuditRequest,
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    mm = db.get(Matchmaker, matchmaker_id)
    if not mm:
        raise HTTPException(status_code=404, detail="红娘记录不存在")

    mm.status = payload.action
    mm.audit_remark = payload.remark.strip()
    if payload.action == "approved":
        mm.level = payload.level
        mm.commission_rate = payload.commission_rate
        mm.approved_at = utc_now()

    _log_audit(db, "matchmaker", mm.id, payload.action, payload.remark.strip(), admin.id)
    create_notification(
        db,
        user_id=mm.user_id,
        category="audit",
        title="红娘入驻审核通过" if payload.action == "approved" else "红娘入驻申请未通过",
        content=(
            f"您已成为平台认证红娘，专属邀请码 {mm.invite_code}，本月提成比例 {int(Decimal(mm.commission_rate) * 100)}%。"
            if payload.action == "approved"
            else f"红娘申请未通过：{payload.remark or '资料不符合要求'}"
        ),
    )
    db.commit()
    return {
        "id": mm.id,
        "status": mm.status,
        "level": mm.level,
        "commission_rate": float(mm.commission_rate),
    }


@router.post("/matchmakers/recalc-monthly")
def recalc_monthly(
    payload: RecalcMonthlyRequest | None = None,
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    year_month = payload.year_month if payload else None
    result = recalc_matchmaker_month(db, year_month)
    _log_audit(db, "matchmaker_month", 0, "recalc", result["year_month"], admin.id)
    db.commit()
    return result


@router.get("/plans")
def list_admin_plans(admin: User = Depends(get_current_admin), db: Session = Depends(get_db)):
    plans = db.query(ProductPlan).order_by(ProductPlan.sort_order.asc(), ProductPlan.id.asc()).all()
    return {"items": [serialize_plan(plan) for plan in plans]}


@router.post("/plans")
def create_plan(
    payload: PlanCreateRequest,
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    code = payload.code.strip().upper()
    if db.query(ProductPlan).filter(ProductPlan.code == code).first():
        raise HTTPException(status_code=400, detail="套餐编码已存在")
    plan = ProductPlan(
        code=code,
        name=payload.name.strip(),
        plan_type=payload.plan_type,
        vip_level=payload.vip_level,
        duration_days=payload.duration_days,
        price=payload.price,
        original_price=payload.original_price,
        daily_match_limit=payload.daily_match_limit,
        pack_count=payload.pack_count,
        benefits_json=json.dumps(payload.benefits, ensure_ascii=False),
        is_active=payload.is_active,
        sort_order=payload.sort_order,
    )
    db.add(plan)
    db.commit()
    db.refresh(plan)
    return serialize_plan(plan)


@router.put("/plans/{plan_id}")
def update_plan(
    plan_id: int,
    payload: PlanUpdateRequest,
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    plan = db.get(ProductPlan, plan_id)
    if not plan:
        raise HTTPException(status_code=404, detail="套餐不存在")
    data = payload.model_dump(exclude_unset=True)
    if "benefits" in data:
        plan.benefits_json = json.dumps(data.pop("benefits") or [], ensure_ascii=False)
    for key, value in data.items():
        setattr(plan, key, value)
    db.commit()
    db.refresh(plan)
    return serialize_plan(plan)


@router.get("/orders")
def list_admin_orders(admin: User = Depends(get_current_admin), db: Session = Depends(get_db)):
    rows = (
        db.query(Order, ProductPlan, User)
        .join(ProductPlan, Order.plan_id == ProductPlan.id)
        .join(User, Order.user_id == User.id)
        .order_by(Order.id.desc())
        .limit(100)
        .all()
    )
    return {
        "items": [
            {
                "order_no": order.order_no,
                "user_id": user.id,
                "user_phone": user.phone,
                "plan_name": plan.name,
                "plan_code": plan.code,
                "order_type": order.order_type,
                "amount": float(order.amount),
                "pay_channel": order.pay_channel,
                "status": order.status,
                "paid_at": order.paid_at.isoformat() if order.paid_at else None,
                "refunded_at": order.refunded_at.isoformat() if order.refunded_at else None,
                "refund_remark": order.refund_remark,
                "created_at": order.created_at.isoformat(),
            }
            for order, plan, user in rows
        ]
    }


@router.post("/orders/{order_no}/refund")
def refund_order(
    order_no: str,
    payload: RefundRequest,
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    order = db.query(Order).filter(Order.order_no == order_no).first()
    if not order:
        raise HTTPException(status_code=404, detail="订单不存在")
    _log_audit(db, "order_refund", order.id, "refunded", payload.remark.strip(), admin.id)
    return refund_paid_order(db, order_no, payload.remark.strip(), admin.id)


@router.post("/commissions/settle-all")
def force_settle_frozen_commissions(admin: User = Depends(get_current_admin), db: Session = Depends(get_db)):
    now = utc_now()
    rows = db.query(CommissionLedger).filter(CommissionLedger.status == "frozen").all()
    for row in rows:
        row.status = "available"
        row.settled_at = now
    db.commit()
    return {"settled_count": len(rows)}


@router.get("/commission-tiers")
def list_commission_tiers(admin: User = Depends(get_current_admin), db: Session = Depends(get_db)):
    rows = (
        db.query(CommissionTierConfig)
        .order_by(CommissionTierConfig.sort_order.asc(), CommissionTierConfig.min_amount.asc())
        .all()
    )
    return {
        "items": [
            {
                "id": row.id,
                "tier_code": row.tier_code,
                "min_amount": float(row.min_amount),
                "max_amount": float(row.max_amount) if row.max_amount is not None else None,
                "commission_rate": float(row.commission_rate),
                "sort_order": row.sort_order,
            }
            for row in rows
        ]
    }


@router.put("/commission-tiers/{tier_id}")
def update_commission_tier(
    tier_id: int,
    payload: TierUpdateRequest,
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    tier = db.get(CommissionTierConfig, tier_id)
    if not tier:
        raise HTTPException(status_code=404, detail="阶梯配置不存在")
    data = payload.model_dump(exclude_unset=True)
    for key, value in data.items():
        setattr(tier, key, value)
    db.commit()
    db.refresh(tier)
    return {
        "id": tier.id,
        "tier_code": tier.tier_code,
        "min_amount": float(tier.min_amount),
        "max_amount": float(tier.max_amount) if tier.max_amount is not None else None,
        "commission_rate": float(tier.commission_rate),
    }


@router.get("/withdrawals")
def list_admin_withdrawals(
    status: str = Query(default="all"),
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    query = db.query(Withdrawal, Matchmaker).join(Matchmaker, Withdrawal.matchmaker_id == Matchmaker.id)
    if status != "all":
        query = query.filter(Withdrawal.status == status)
    rows = query.order_by(Withdrawal.id.desc()).limit(100).all()
    return {
        "items": [
            {
                "id": wd.id,
                "withdraw_no": wd.withdraw_no,
                "matchmaker_id": mm.id,
                "matchmaker_name": mm.real_name,
                "amount": float(wd.amount),
                "channel": wd.channel,
                "account_info": wd.account_info,
                "receive_qr_url": wd.receive_qr_url,
                "payout_proof_url": wd.payout_proof_url,
                "status": wd.status,
                "audit_remark": wd.audit_remark,
                "paid_at": wd.paid_at.isoformat() if wd.paid_at else None,
                "created_at": wd.created_at.isoformat(),
            }
            for wd, mm in rows
        ]
    }


@router.post("/withdrawals/{withdrawal_id}/review")
def review_withdrawal(
    withdrawal_id: int,
    payload: WithdrawalAuditRequest,
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    wd = db.get(Withdrawal, withdrawal_id)
    if not wd:
        raise HTTPException(status_code=404, detail="提现单不存在")
    if wd.status in ("paid", "rejected"):
        raise HTTPException(status_code=400, detail="该提现单已终态，不可重复操作")

    mm = db.get(Matchmaker, wd.matchmaker_id)
    wd.status = payload.action
    wd.audit_remark = payload.remark.strip()
    wd.reviewed_by = admin.id
    if payload.action == "paid":
        wd.paid_at = utc_now()
        if payload.payout_proof_url:
            wd.payout_proof_url = payload.payout_proof_url.strip()[:255]

    _log_audit(db, "withdrawal", wd.id, payload.action, payload.remark.strip(), admin.id)
    if mm:
        status_text = {"approved": "已通过待打款", "paid": "已打款到账", "rejected": "已驳回并退回余额"}[payload.action]
        create_notification(
            db,
            user_id=mm.user_id,
            category="commission",
            title=f"提现申请{status_text}",
            content=f"提现单 {wd.withdraw_no}（¥{Decimal(wd.amount):.2f}）状态更新为：{status_text}。{wd.audit_remark}",
            related_id=wd.id,
        )
    db.commit()
    return {
        "id": wd.id,
        "withdraw_no": wd.withdraw_no,
        "status": wd.status,
        "payout_proof_url": wd.payout_proof_url,
    }


@router.get("/reports")
def list_admin_reports(
    status: str = Query(default="pending"),
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    query = db.query(UserReport)
    if status != "all":
        query = query.filter(UserReport.status == status)
    rows = query.order_by(UserReport.id.desc()).limit(100).all()
    return {
        "items": [
            {
                "id": row.id,
                "reporter_id": row.reporter_id,
                "target_user_id": row.target_user_id,
                "reason": row.reason,
                "detail": row.detail,
                "evidence_urls": json.loads(row.evidence_urls_json or "[]"),
                "status": row.status,
                "handle_remark": row.handle_remark,
                "created_at": row.created_at.isoformat(),
            }
            for row in rows
        ]
    }


@router.post("/reports/{report_id}/handle")
def handle_report(
    report_id: int,
    payload: ReportHandleRequest,
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    report = db.get(UserReport, report_id)
    if not report:
        raise HTTPException(status_code=404, detail="举报记录不存在")

    report.status = payload.action
    report.handle_remark = payload.remark.strip()
    report.handled_by = admin.id
    report.handled_at = utc_now()

    if payload.ban_target_user:
        target = db.get(User, report.target_user_id)
        if target and target.role != "admin":
            target.status = "banned"

    _log_audit(db, "report", report.id, payload.action, payload.remark.strip(), admin.id)
    create_notification(
        db,
        user_id=report.reporter_id,
        category="system",
        title="举报处理结果通知",
        content=f"您提交的举报已处理完毕：{payload.remark or '平台已按社区规范处置'}。",
        related_id=report.id,
    )
    db.commit()
    return {"id": report.id, "status": report.status, "banned": payload.ban_target_user}


@router.get("/system-configs")
def list_system_configs(admin: User = Depends(get_current_admin), db: Session = Depends(get_db)):
    rows = db.query(SystemConfig).order_by(SystemConfig.key.asc()).all()
    return {
        "configs": {row.key: row.value for row in rows},
        "items": [
            {"key": row.key, "value": row.value, "updated_at": row.updated_at.isoformat() if row.updated_at else None}
            for row in rows
        ],
    }


@router.put("/system-configs")
def update_system_configs(
    payload: SystemConfigUpdateRequest,
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    for key, value in payload.configs.items():
        set_config_value(db, key.strip(), str(value))
    db.commit()
    rows = db.query(SystemConfig).order_by(SystemConfig.key.asc()).all()
    return {"configs": {row.key: row.value for row in rows}}
