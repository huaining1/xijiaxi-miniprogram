import json
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_admin
from app.core.security import utc_now
from app.models.commerce import (
    CommissionLedger,
    InviteRelation,
    Matchmaker,
    VipOrder,
    VipPlan,
    Withdrawal,
)
from app.models.social import UserReport
from app.models.user import AuditRecord, RealnameVerification, User, UserProfile
from app.schemas import (
    AuditDecisionRequest,
    MatchmakerAuditRequest,
    ReportHandleRequest,
    WithdrawalAuditRequest,
)
from app.services.common import create_notification, serialize_profile
from app.ws.manager import ws_manager

router = APIRouter(prefix="/admin", tags=["运营管理后台 (A-04/B-04/B-12/举报/数据看板)"])


def _log_audit(db: Session, target_type: str, target_id: int, action: str, remark: str, operator_id: int) -> None:
    db.add(
        AuditRecord(
            target_type=target_type,
            target_id=target_id,
            action=action,
            remark=remark,
            operator_id=operator_id,
        )
    )


@router.get("/dashboard")
def get_admin_dashboard(admin: User = Depends(get_current_admin), db: Session = Depends(get_db)):
    total_users = db.query(func.count(User.id)).filter(User.role == "user").scalar() or 0
    pending_profiles = (
        db.query(func.count(UserProfile.id))
        .join(User, User.id == UserProfile.user_id)
        .filter(User.role == "user", UserProfile.profile_audit_status == "pending")
        .scalar()
        or 0
    )
    pending_realnames = (
        db.query(func.count(RealnameVerification.id))
        .filter(RealnameVerification.status == "pending")
        .scalar()
        or 0
    )
    pending_matchmakers = (
        db.query(func.count(Matchmaker.id)).filter(Matchmaker.status == "pending").scalar() or 0
    )
    approved_matchmakers = (
        db.query(func.count(Matchmaker.id)).filter(Matchmaker.status == "approved").scalar() or 0
    )
    total_vip_revenue = (
        db.query(func.coalesce(func.sum(VipOrder.amount), 0))
        .filter(VipOrder.status == "paid")
        .scalar()
        or Decimal("0.00")
    )
    total_commission = (
        db.query(func.coalesce(func.sum(CommissionLedger.commission_amount), 0))
        .filter(CommissionLedger.status != "reversed")
        .scalar()
        or Decimal("0.00")
    )
    pending_withdrawals = (
        db.query(func.count(Withdrawal.id)).filter(Withdrawal.status == "pending").scalar() or 0
    )
    pending_reports = (
        db.query(func.count(UserReport.id)).filter(UserReport.status == "pending").scalar() or 0
    )

    return {
        "total_users": int(total_users),
        "online_ws_users": ws_manager.online_count(),
        "pending_profiles": int(pending_profiles),
        "pending_realnames": int(pending_realnames),
        "pending_matchmakers": int(pending_matchmakers),
        "approved_matchmakers": int(approved_matchmakers),
        "total_vip_revenue": float(total_vip_revenue),
        "total_commission": float(total_commission),
        "pending_withdrawals": int(pending_withdrawals),
        "pending_reports": int(pending_reports),
    }


# ---------- A-04 资料人工审核 ----------
@router.get("/audits/profiles")
def list_profile_audits(
    status: str = Query(default="pending"),
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    query = (
        db.query(User, UserProfile)
        .join(UserProfile, User.id == UserProfile.user_id)
        .filter(User.role == "user")
    )
    if status != "all":
        query = query.filter(UserProfile.profile_audit_status == status)
    rows = query.order_by(UserProfile.updated_at.desc()).limit(100).all()
    return {"items": [serialize_profile(u, p, include_private=True) for u, p in rows]}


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

    profile.profile_audit_status = payload.action
    profile.profile_audit_remark = payload.remark.strip()
    _log_audit(db, "profile", user_id, payload.action, payload.remark.strip(), admin.id)

    title = "个人资料审核通过" if payload.action == "approved" else "个人资料审核未通过"
    content = (
        "您的个人资料已通过审核，现已展示在推荐与发现列表中。"
        if payload.action == "approved"
        else f"您的个人资料未通过审核，原因：{payload.remark or '请补充真实清晰的资料后重新提交'}。"
    )
    create_notification(db, user_id=user_id, category="audit", title=title, content=content)
    db.commit()
    return {"user_id": user_id, "profile_audit_status": profile.profile_audit_status}


# ---------- A-02 实名认证人工复核 ----------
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
                "id": r.id,
                "user_id": r.user_id,
                "real_name": r.real_name,
                "id_card_masked": r.id_card_masked,
                "front_image_url": r.front_image_url,
                "status": r.status,
                "provider": r.provider,
                "remark": r.remark,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ]
    }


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


# ---------- B-04 红娘入驻审核与分佣比例管理 ----------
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
    for m in rows:
        invitees = db.query(InviteRelation).filter(InviteRelation.inviter_matchmaker_id == m.id).count()
        items.append(
            {
                "id": m.id,
                "user_id": m.user_id,
                "invite_code": m.invite_code,
                "level": m.level,
                "commission_rate": float(m.commission_rate),
                "status": m.status,
                "real_name": m.real_name,
                "wechat_id": m.wechat_id,
                "city": m.city,
                "intro": m.intro,
                "audit_remark": m.audit_remark,
                "invitee_count": invitees,
                "created_at": m.created_at.isoformat(),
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
            f"您已成为平台认证红娘，专属邀请码 {mm.invite_code}，消费提成比例 {int(Decimal(mm.commission_rate) * 100)}%。"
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


# ---------- VIP 订单与佣金结算 / 提现审核 (B-12) ----------
@router.get("/orders")
def list_admin_orders(admin: User = Depends(get_current_admin), db: Session = Depends(get_db)):
    rows = (
        db.query(VipOrder, VipPlan, User)
        .join(VipPlan, VipOrder.plan_id == VipPlan.id)
        .join(User, VipOrder.user_id == User.id)
        .order_by(VipOrder.id.desc())
        .limit(100)
        .all()
    )
    return {
        "items": [
            {
                "order_no": o.order_no,
                "user_id": u.id,
                "user_phone": u.phone,
                "plan_name": p.name,
                "amount": float(o.amount),
                "pay_channel": o.pay_channel,
                "status": o.status,
                "paid_at": o.paid_at.isoformat() if o.paid_at else None,
                "created_at": o.created_at.isoformat(),
            }
            for o, p, u in rows
        ]
    }


@router.post("/commissions/settle-all")
def force_settle_frozen_commissions(
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """运营工具：手动将冻结中佣金立即解冻为可提现（便于测试或提前结算）。"""
    now = utc_now()
    rows = db.query(CommissionLedger).filter(CommissionLedger.status == "frozen").all()
    for row in rows:
        row.status = "available"
        row.settled_at = now
    db.commit()
    return {"settled_count": len(rows)}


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
                "id": w.id,
                "withdraw_no": w.withdraw_no,
                "matchmaker_id": m.id,
                "matchmaker_name": m.real_name,
                "amount": float(w.amount),
                "channel": w.channel,
                "account_info": w.account_info,
                "status": w.status,
                "audit_remark": w.audit_remark,
                "paid_at": w.paid_at.isoformat() if w.paid_at else None,
                "created_at": w.created_at.isoformat(),
            }
            for w, m in rows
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
    return {"id": wd.id, "withdraw_no": wd.withdraw_no, "status": wd.status}


# ---------- A-17 举报处置 ----------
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
                "id": r.id,
                "reporter_id": r.reporter_id,
                "target_user_id": r.target_user_id,
                "reason": r.reason,
                "detail": r.detail,
                "evidence_urls": json.loads(r.evidence_urls_json or "[]"),
                "status": r.status,
                "handle_remark": r.handle_remark,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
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
