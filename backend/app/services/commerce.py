from datetime import timedelta
from decimal import Decimal, ROUND_HALF_UP

from fastapi import HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import generate_code, utc_now
from app.models.commerce import (
    CommissionLedger,
    InviteRelation,
    Matchmaker,
    VipOrder,
    VipPlan,
    Withdrawal,
)
from app.models.user import User
from app.services.common import create_notification

TWO_PLACES = Decimal("0.01")


def bind_invite_relation(
    db: Session,
    invitee_user_id: int,
    invite_code: str,
    channel: str = "link",
    strict: bool = False,
) -> InviteRelation | None:
    """B-08 邀请关系绑定：单用户终身唯一归属，严禁自邀与重复换绑。"""
    existing = db.query(InviteRelation).filter(InviteRelation.invitee_user_id == invitee_user_id).first()
    if existing:
        if strict:
            raise HTTPException(status_code=400, detail="您已绑定过邀请红娘，不可重复绑定")
        return existing

    code = invite_code.strip().upper()
    mm = (
        db.query(Matchmaker)
        .filter(Matchmaker.invite_code == code, Matchmaker.status == "approved")
        .first()
    )
    if not mm:
        if strict:
            raise HTTPException(status_code=404, detail="无效的红娘邀请码")
        return None
    if mm.user_id == invitee_user_id:
        if strict:
            raise HTTPException(status_code=400, detail="不能绑定自己的邀请码")
        return None

    rel = InviteRelation(
        inviter_user_id=mm.user_id,
        inviter_matchmaker_id=mm.id,
        invitee_user_id=invitee_user_id,
        channel=channel,
    )
    db.add(rel)
    create_notification(
        db,
        user_id=mm.user_id,
        category="commission",
        title="新增邀请客户",
        content=f"您通过推广渠道成功绑定了 1 位新单身用户（UID:{invitee_user_id}）",
        related_id=invitee_user_id,
    )
    return rel


def settle_vip_order_payment(
    db: Session,
    order_no: str,
    wx_transaction_id: str,
) -> tuple[VipOrder, CommissionLedger | None]:
    """幂等完成 VIP 订单支付：激活/续期会员 + 自动生成红娘消费提成账本（B-09）。"""
    order = db.query(VipOrder).filter(VipOrder.order_no == order_no).first()
    if not order:
        raise HTTPException(status_code=404, detail="订单不存在")
    if order.status == "paid":
        existing_ledger = (
            db.query(CommissionLedger).filter(CommissionLedger.order_no == order.order_no).first()
        )
        return order, existing_ledger
    if order.status != "pending":
        raise HTTPException(status_code=400, detail=f"订单状态不可支付：{order.status}")

    plan = db.get(VipPlan, order.plan_id)
    user = db.get(User, order.user_id)
    if not plan or not user:
        raise HTTPException(status_code=404, detail="订单关联用户或套餐异常")

    now = utc_now()
    order.status = "paid"
    order.wx_transaction_id = wx_transaction_id
    order.paid_at = now

    base_time = user.vip_expire_at if (user.vip_expire_at and user.vip_expire_at > now) else now
    user.vip_level = max(user.vip_level, plan.vip_level)
    user.vip_expire_at = base_time + timedelta(days=plan.duration_days)

    create_notification(
        db,
        user_id=user.id,
        category="system",
        title="VIP 会员已生效",
        content=f"您已成功开通「{plan.name}」，有效期至 {user.vip_expire_at.strftime('%Y-%m-%d')}。",
        related_id=order.id,
    )

    # B-09 消费提成（10%–30%）：检查是否存在红娘邀请绑定关系
    ledger: CommissionLedger | None = None
    invite_rel = db.query(InviteRelation).filter(InviteRelation.invitee_user_id == user.id).first()
    if invite_rel:
        mm = db.get(Matchmaker, invite_rel.inviter_matchmaker_id)
        if mm and mm.status == "approved":
            settings = get_settings()
            rate = Decimal(mm.commission_rate)
            commission_amount = (Decimal(order.amount) * rate).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
            freeze_days = max(0, settings.COMMISSION_FREEZE_DAYS)
            freeze_until = now + timedelta(days=freeze_days)
            initial_status = "available" if freeze_days == 0 else "frozen"
            ledger = CommissionLedger(
                matchmaker_id=mm.id,
                order_no=order.order_no,
                order_type="vip",
                buyer_user_id=user.id,
                order_amount=Decimal(order.amount),
                commission_rate=rate,
                commission_amount=commission_amount,
                level_type="direct",
                status=initial_status,
                freeze_until=freeze_until,
                settled_at=now if initial_status == "available" else None,
            )
            db.add(ledger)
            create_notification(
                db,
                user_id=mm.user_id,
                category="commission",
                title="您有一笔新消费提成",
                content=f"您邀请的用户开通「{plan.name}」，产生提成 ¥{commission_amount:.2f}（比例 {int(rate * 100)}%）。",
                related_id=order.id,
            )

    db.commit()
    db.refresh(order)
    if ledger:
        db.refresh(ledger)
    return order, ledger


def auto_settle_matured_commissions(db: Session, matchmaker_id: int | None = None) -> int:
    """将冻结期已满的佣金自动转为可提现状态。"""
    now = utc_now()
    query = db.query(CommissionLedger).filter(
        CommissionLedger.status == "frozen",
        CommissionLedger.freeze_until <= now,
    )
    if matchmaker_id is not None:
        query = query.filter(CommissionLedger.matchmaker_id == matchmaker_id)
    rows = query.all()
    for row in rows:
        row.status = "available"
        row.settled_at = now
    if rows:
        db.commit()
    return len(rows)


def compute_commission_summary(db: Session, matchmaker_id: int) -> dict[str, Decimal]:
    auto_settle_matured_commissions(db, matchmaker_id=matchmaker_id)

    frozen = (
        db.query(func.coalesce(func.sum(CommissionLedger.commission_amount), 0))
        .filter(CommissionLedger.matchmaker_id == matchmaker_id, CommissionLedger.status == "frozen")
        .scalar()
    )
    available_earned = (
        db.query(func.coalesce(func.sum(CommissionLedger.commission_amount), 0))
        .filter(CommissionLedger.matchmaker_id == matchmaker_id, CommissionLedger.status == "available")
        .scalar()
    )
    withdrawn_paid = (
        db.query(func.coalesce(func.sum(Withdrawal.amount), 0))
        .filter(Withdrawal.matchmaker_id == matchmaker_id, Withdrawal.status == "paid")
        .scalar()
    )
    withdrawing_locked = (
        db.query(func.coalesce(func.sum(Withdrawal.amount), 0))
        .filter(Withdrawal.matchmaker_id == matchmaker_id, Withdrawal.status.in_(["pending", "approved"]))
        .scalar()
    )

    frozen_d = Decimal(frozen).quantize(TWO_PLACES)
    available_earned_d = Decimal(available_earned).quantize(TWO_PLACES)
    paid_d = Decimal(withdrawn_paid).quantize(TWO_PLACES)
    locked_d = Decimal(withdrawing_locked).quantize(TWO_PLACES)
    withdrawable_d = max(Decimal("0.00"), (available_earned_d - paid_d - locked_d).quantize(TWO_PLACES))
    total_earned_d = (frozen_d + available_earned_d).quantize(TWO_PLACES)

    return {
        "total_earned": total_earned_d,
        "frozen_amount": frozen_d,
        "withdrawable_amount": withdrawable_d,
        "withdrawing_amount": locked_d,
        "withdrawn_amount": paid_d,
    }


def create_withdrawal_request(
    db: Session,
    matchmaker: Matchmaker,
    amount: Decimal,
    channel: str,
    account_info: str,
) -> Withdrawal:
    amount_d = Decimal(amount).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
    if amount_d < Decimal("1.00"):
        raise HTTPException(status_code=400, detail="最低提现金额为 1.00 元")

    # 在 MySQL/PG 下行锁防止并发双花；SQLite 单写入串行天然互斥
    if db.bind and db.bind.dialect.name != "sqlite":
        db.query(Matchmaker).filter(Matchmaker.id == matchmaker.id).with_for_update().first()

    summary = compute_commission_summary(db, matchmaker.id)
    if amount_d > summary["withdrawable_amount"]:
        raise HTTPException(
            status_code=400,
            detail=f"可提现余额不足（当前可提现 ¥{summary['withdrawable_amount']:.2f}）",
        )

    withdrawal = Withdrawal(
        withdraw_no=generate_code("WD", 12),
        matchmaker_id=matchmaker.id,
        amount=amount_d,
        channel=channel,
        account_info=account_info.strip(),
        status="pending",
    )
    db.add(withdrawal)
    db.commit()
    db.refresh(withdrawal)
    return withdrawal
