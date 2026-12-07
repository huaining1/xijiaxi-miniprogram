from datetime import datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP

from fastapi import HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import generate_code, utc_now
from app.models.commerce import (
    CommissionLedger,
    CommissionTierConfig,
    InviteRelation,
    Matchmaker,
    MatchmakerMonthlyStat,
    Order,
    ProductPlan,
    UserMatchPack,
    Withdrawal,
)
from app.models.user import RealnameVerification, User
from app.services.common import (
    create_notification,
    get_config_decimal,
    get_config_int,
)

TWO_PLACES = Decimal("0.01")
FOUR_PLACES = Decimal("0.0001")


def money(value) -> Decimal:
    if value is None:
        return Decimal("0.00")
    return Decimal(str(value)).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def previous_year_month(now: datetime | None = None) -> str:
    current = now or utc_now()
    year = current.year
    month = current.month - 1
    if month == 0:
        month = 12
        year -= 1
    return f"{year:04d}-{month:02d}"


def month_range(year_month: str) -> tuple[datetime, datetime]:
    try:
        year_str, month_str = year_month.split("-")
        year = int(year_str)
        month = int(month_str)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="月份格式应为 YYYY-MM") from exc
    if month < 1 or month > 12:
        raise HTTPException(status_code=400, detail="月份格式应为 YYYY-MM")
    start = datetime(year, month, 1)
    if month == 12:
        end = datetime(year + 1, 1, 1)
    else:
        end = datetime(year, month + 1, 1)
    return start, end


def protect_days(db: Session) -> int:
    return max(1, get_config_int(db, "invite_protect_days", 90))


def freeze_days(db: Session) -> int:
    settings = get_settings()
    return max(0, get_config_int(db, "commission_freeze_days", settings.COMMISSION_FREEZE_DAYS))


def min_withdrawal_amount(db: Session) -> Decimal:
    return money(get_config_decimal(db, "min_withdrawal_amount", Decimal("50.00")))


def get_effective_invite(db: Session, user_id: int, now: datetime | None = None) -> InviteRelation | None:
    current = now or utc_now()
    return (
        db.query(InviteRelation)
        .filter(
            InviteRelation.invitee_user_id == user_id,
            InviteRelation.status == "active",
            InviteRelation.expire_at.is_not(None),
            InviteRelation.expire_at > current,
        )
        .order_by(InviteRelation.id.desc())
        .first()
    )


def _id_hashes(db: Session, user_id: int) -> set[str]:
    rows = (
        db.query(RealnameVerification.id_card_hash)
        .filter(
            RealnameVerification.user_id == user_id,
            RealnameVerification.status != "rejected",
        )
        .all()
    )
    return {row[0] for row in rows if row[0]}


def _identity_conflict(db: Session, matchmaker: Matchmaker, invitee: User) -> str | None:
    if matchmaker.user_id == invitee.id:
        return "不能使用自己的邀请码"
    inviter = db.get(User, matchmaker.user_id)
    if inviter and invitee.phone and inviter.phone and invitee.phone == inviter.phone:
        return "同手机号不能建立邀请关系"
    if inviter and invitee.wx_openid and inviter.wx_openid and invitee.wx_openid == inviter.wx_openid:
        return "同微信账号不能建立邀请关系"
    if _id_hashes(db, invitee.id) & _id_hashes(db, matchmaker.user_id):
        return "同实名证件不能自邀套佣"
    return None


def _find_matchmaker_by_code(db: Session, invite_code: str) -> Matchmaker | None:
    code = invite_code.strip().upper()
    return (
        db.query(Matchmaker)
        .filter(Matchmaker.invite_code == code, Matchmaker.status == "approved")
        .first()
    )


def bind_invite_relation(
    db: Session,
    invitee_user_id: int,
    invite_code: str,
    channel: str = "link",
    strict: bool = False,
) -> InviteRelation | None:
    """注册带码直接绑定；手动补绑限 7 天且未消费；保护期结束后允许重新归属。"""
    invitee = db.get(User, invitee_user_id)
    if not invitee:
        if strict:
            raise HTTPException(status_code=404, detail="用户不存在")
        return None

    mm = _find_matchmaker_by_code(db, invite_code)
    if not mm:
        if strict:
            raise HTTPException(status_code=404, detail="无效的红娘邀请码")
        return None

    conflict = _identity_conflict(db, mm, invitee)
    if conflict:
        if strict:
            raise HTTPException(status_code=400, detail=conflict)
        return None

    now = utc_now()
    active = get_effective_invite(db, invitee.id, now)
    if active:
        if strict:
            raise HTTPException(status_code=400, detail="您已绑定过邀请红娘，不可重复绑定")
        return active

    stale_rows = (
        db.query(InviteRelation)
        .filter(InviteRelation.invitee_user_id == invitee.id, InviteRelation.status == "active")
        .all()
    )
    ever_bound = (
        db.query(InviteRelation.id).filter(InviteRelation.invitee_user_id == invitee.id).first() is not None
    )
    for row in stale_rows:
        row.status = "expired"

    if strict and not ever_bound:
        if invitee.created_at < now - timedelta(days=7):
            raise HTTPException(status_code=400, detail="已超过注册后 7 天补绑期限")
        paid = (
            db.query(Order.id)
            .filter(Order.user_id == invitee.id, Order.status.in_(["paid", "refunded"]))
            .first()
        )
        if paid:
            raise HTTPException(status_code=400, detail="已发生消费，不能补绑邀请码")

    rel = InviteRelation(
        inviter_user_id=mm.user_id,
        inviter_matchmaker_id=mm.id,
        invitee_user_id=invitee.id,
        channel=channel,
        status="active",
        expire_at=now + timedelta(days=protect_days(db)),
    )
    db.add(rel)
    db.flush()
    create_notification(
        db,
        user_id=mm.user_id,
        category="commission",
        title="新增邀请客户",
        content=f"您通过推广渠道成功绑定了 1 位新单身用户（UID:{invitee.id}），保护期至 {rel.expire_at.strftime('%Y-%m-%d')}。",
        related_id=invitee.id,
    )
    return rel


def resolve_commission_tier(db: Session, amount: Decimal) -> CommissionTierConfig:
    tiers = (
        db.query(CommissionTierConfig)
        .order_by(CommissionTierConfig.sort_order.asc(), CommissionTierConfig.min_amount.asc())
        .all()
    )
    if not tiers:
        raise HTTPException(status_code=500, detail="未配置分佣阶梯")
    sales = money(amount)
    chosen = tiers[0]
    for tier in tiers:
        if sales < money(tier.min_amount):
            continue
        if tier.max_amount is not None and sales > money(tier.max_amount):
            continue
        chosen = tier
    return chosen


def _get_or_create_month_stat(db: Session, matchmaker_id: int, year_month: str) -> MatchmakerMonthlyStat:
    stat = (
        db.query(MatchmakerMonthlyStat)
        .filter(
            MatchmakerMonthlyStat.matchmaker_id == matchmaker_id,
            MatchmakerMonthlyStat.year_month == year_month,
        )
        .first()
    )
    if stat:
        return stat
    stat = MatchmakerMonthlyStat(
        matchmaker_id=matchmaker_id,
        year_month=year_month,
        valid_sales_amount=Decimal("0.00"),
        achieved_rate=Decimal("0.1000"),
    )
    db.add(stat)
    db.flush()
    return stat


def adjust_monthly_sales(db: Session, matchmaker_id: int, amount: Decimal, when: datetime) -> None:
    stat = _get_or_create_month_stat(db, matchmaker_id, when.strftime("%Y-%m"))
    updated = money(Decimal(stat.valid_sales_amount) + money(amount))
    if updated < 0:
        updated = Decimal("0.00")
    stat.valid_sales_amount = updated


def matchmaker_progress(db: Session, mm: Matchmaker) -> dict:
    now = utc_now()
    year_month = now.strftime("%Y-%m")
    stat = (
        db.query(MatchmakerMonthlyStat)
        .filter(
            MatchmakerMonthlyStat.matchmaker_id == mm.id,
            MatchmakerMonthlyStat.year_month == year_month,
        )
        .first()
    )
    sales = money(stat.valid_sales_amount) if stat else Decimal("0.00")
    tiers = (
        db.query(CommissionTierConfig)
        .order_by(CommissionTierConfig.sort_order.asc(), CommissionTierConfig.min_amount.asc())
        .all()
    )
    current_tier = resolve_commission_tier(db, sales) if tiers else None
    higher = [tier for tier in tiers if money(tier.min_amount) > sales]
    if higher:
        nxt = higher[0]
        target = money(nxt.min_amount)
        progress = (sales / target * Decimal("100")).quantize(TWO_PLACES) if target > 0 else Decimal("100.00")
        if progress > 100:
            progress = Decimal("100.00")
        next_code = nxt.tier_code
        next_rate = float(nxt.commission_rate)
        reached_top = False
    else:
        target = money(tiers[-1].min_amount) if tiers else Decimal("0.00")
        progress = Decimal("100.00")
        next_code = None
        next_rate = None
        reached_top = True
    return {
        "current_month": year_month,
        "current_month_sales": float(sales),
        "current_sales_tier_code": current_tier.tier_code if current_tier else None,
        "next_tier_code": next_code,
        "next_tier_target_amount": float(target),
        "next_tier_rate": next_rate,
        "progress_percent": float(progress),
        "reached_top_tier": reached_top,
    }


def create_pending_order(
    db: Session,
    user: User,
    plan_id: int,
    pay_channel: str,
    *,
    plan_type: str | None = None,
) -> tuple[Order, ProductPlan]:
    plan = db.query(ProductPlan).filter(ProductPlan.id == plan_id, ProductPlan.is_active.is_(True)).first()
    if not plan:
        raise HTTPException(status_code=404, detail="商品不存在或已下架")
    if plan_type and plan.plan_type != plan_type:
        raise HTTPException(status_code=400, detail="该入口仅支持对应类型的商品")

    prefix = "VIP" if plan.plan_type == "vip" else "PACK"
    order = Order(
        order_no=generate_code(prefix, 14),
        user_id=user.id,
        plan_id=plan.id,
        order_type=plan.plan_type,
        amount=plan.price,
        pay_channel=pay_channel,
        status="pending",
    )
    db.add(order)
    db.commit()
    db.refresh(order)
    return order, plan


def _ledger_for_order(db: Session, order_no: str) -> CommissionLedger | None:
    return (
        db.query(CommissionLedger)
        .filter(CommissionLedger.order_no == order_no)
        .order_by(CommissionLedger.id.desc())
        .first()
    )


def settle_order_payment(
    db: Session,
    order_no: str,
    wx_transaction_id: str,
    *,
    user_id: int | None = None,
) -> tuple[Order, CommissionLedger | None]:
    order = db.query(Order).filter(Order.order_no == order_no).first()
    if not order:
        raise HTTPException(status_code=404, detail="订单不存在")
    if user_id is not None and order.user_id != user_id:
        raise HTTPException(status_code=404, detail="订单不存在")
    if order.status == "paid":
        return order, _ledger_for_order(db, order.order_no)
    if order.status != "pending":
        raise HTTPException(status_code=400, detail=f"订单状态不可支付：{order.status}")

    plan = db.get(ProductPlan, order.plan_id)
    user = db.get(User, order.user_id)
    if not plan or not user:
        raise HTTPException(status_code=404, detail="订单关联用户或套餐异常")

    now = utc_now()
    order.status = "paid"
    order.wx_transaction_id = wx_transaction_id
    order.paid_at = now

    if plan.plan_type == "vip":
        base_time = user.vip_expire_at if (user.vip_expire_at and user.vip_expire_at > now) else now
        user.vip_level = max(user.vip_level or 0, plan.vip_level or 0)
        user.vip_expire_at = base_time + timedelta(days=int(plan.duration_days))
        create_notification(
            db,
            user_id=user.id,
            category="system",
            title="VIP 会员已生效",
            content=f"您已成功开通「{plan.name}」，有效期至 {user.vip_expire_at.strftime('%Y-%m-%d')}。",
            related_id=order.id,
        )
    else:
        pack = UserMatchPack(
            user_id=user.id,
            order_no=order.order_no,
            total_count=int(plan.pack_count),
            remaining_count=int(plan.pack_count),
            expire_at=now + timedelta(days=int(plan.duration_days)),
            status="active",
        )
        db.add(pack)
        create_notification(
            db,
            user_id=user.id,
            category="system",
            title="牵线次卡已到账",
            content=f"您已购买「{plan.name}」，获得 {plan.pack_count} 次牵线，有效期至 {pack.expire_at.strftime('%Y-%m-%d')}。",
            related_id=order.id,
        )

    ledger: CommissionLedger | None = None
    invite_rel = get_effective_invite(db, user.id, now)
    if invite_rel:
        mm = db.get(Matchmaker, invite_rel.inviter_matchmaker_id)
        if mm and mm.status == "approved" and mm.user_id != user.id:
            rate = Decimal(mm.commission_rate).quantize(FOUR_PLACES)
            commission_amount = (money(order.amount) * rate).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
            days = freeze_days(db)
            freeze_until = now + timedelta(days=days)
            initial_status = "available" if days == 0 else "frozen"
            ledger = CommissionLedger(
                matchmaker_id=mm.id,
                order_no=order.order_no,
                order_type=order.order_type,
                buyer_user_id=user.id,
                order_amount=money(order.amount),
                commission_rate=rate,
                commission_amount=commission_amount,
                level_type="direct",
                status=initial_status,
                freeze_until=freeze_until,
                settled_at=now if initial_status == "available" else None,
            )
            db.add(ledger)
            adjust_monthly_sales(db, mm.id, money(order.amount), now)
            invite_rel.expire_at = now + timedelta(days=protect_days(db))
            create_notification(
                db,
                user_id=mm.user_id,
                category="commission",
                title="您有一笔新消费提成",
                content=f"您邀请的用户购买「{plan.name}」，产生提成 ¥{commission_amount:.2f}（比例 {int(rate * 100)}%）。",
                related_id=order.id,
            )

    db.commit()
    db.refresh(order)
    if ledger:
        db.refresh(ledger)
    return order, ledger


def refund_paid_order(db: Session, order_no: str, remark: str, operator_id: int) -> dict:
    order = db.query(Order).filter(Order.order_no == order_no).first()
    if not order:
        raise HTTPException(status_code=404, detail="订单不存在")
    if order.status != "paid":
        raise HTTPException(status_code=400, detail="仅已支付订单可退款")

    plan = db.get(ProductPlan, order.plan_id)
    user = db.get(User, order.user_id)
    if not user:
        raise HTTPException(status_code=404, detail="订单用户不存在")

    now = utc_now()
    order.status = "refunded"
    order.refunded_at = now
    order.refund_remark = (remark or "人工标记退款")[:255]

    if order.order_type == "vip" and plan and user.vip_expire_at:
        user.vip_expire_at = user.vip_expire_at - timedelta(days=int(plan.duration_days))
    if order.order_type == "vip" and (not user.vip_expire_at or user.vip_expire_at <= utc_now()):
        user.vip_level = 0

    pack = db.query(UserMatchPack).filter(UserMatchPack.order_no == order.order_no).first()
    if pack:
        pack.remaining_count = 0
        pack.status = "refunded"

    reversed_amount = Decimal("0.00")
    ledgers = (
        db.query(CommissionLedger)
        .filter(CommissionLedger.order_no == order.order_no, CommissionLedger.status != "reversed")
        .all()
    )
    for ledger in ledgers:
        adjust_monthly_sales(db, ledger.matchmaker_id, -money(ledger.order_amount), ledger.created_at)
        ledger.status = "reversed"
        reversed_amount += money(ledger.commission_amount)
        mm = db.get(Matchmaker, ledger.matchmaker_id)
        if mm:
            create_notification(
                db,
                user_id=mm.user_id,
                category="commission",
                title="一笔提成已撤销",
                content=f"订单 {order.order_no} 已退款，对应提成 ¥{money(ledger.commission_amount):.2f} 已撤销。",
                related_id=order.id,
            )

    create_notification(
        db,
        user_id=user.id,
        category="system",
        title="订单已退款",
        content=f"订单 {order.order_no} 已人工退款，相关会员天数或未消耗次卡已回退。",
        related_id=order.id,
    )
    db.commit()
    db.refresh(order)
    db.refresh(user)
    return {
        "order_no": order.order_no,
        "status": order.status,
        "refunded_at": order.refunded_at.isoformat() if order.refunded_at else None,
        "commission_reversed_amount": float(money(reversed_amount)),
        "vip_level": user.vip_level if user.vip_expire_at and user.vip_expire_at > utc_now() else 0,
        "vip_expire_at": user.vip_expire_at.isoformat() if user.vip_expire_at else None,
        "pack_remaining": pack.remaining_count if pack else None,
        "operator_id": operator_id,
    }


def recalc_matchmaker_month(db: Session, year_month: str | None = None) -> dict:
    target = year_month or previous_year_month()
    start, end = month_range(target)
    matchmakers = db.query(Matchmaker).filter(Matchmaker.status == "approved").all()
    items = []
    for mm in matchmakers:
        total = (
            db.query(func.coalesce(func.sum(CommissionLedger.order_amount), 0))
            .filter(
                CommissionLedger.matchmaker_id == mm.id,
                CommissionLedger.status != "reversed",
                CommissionLedger.created_at >= start,
                CommissionLedger.created_at < end,
            )
            .scalar()
        )
        sales = money(total)
        tier = resolve_commission_tier(db, sales)
        stat = _get_or_create_month_stat(db, mm.id, target)
        stat.valid_sales_amount = sales
        stat.achieved_rate = Decimal(tier.commission_rate).quantize(FOUR_PLACES)
        stat.finalized_at = utc_now()
        mm.commission_rate = stat.achieved_rate
        items.append(
            {
                "matchmaker_id": mm.id,
                "valid_sales_amount": float(sales),
                "achieved_rate": float(stat.achieved_rate),
                "tier_code": tier.tier_code,
            }
        )
    db.commit()
    return {"year_month": target, "updated_count": len(items), "items": items}


def auto_settle_matured_commissions(db: Session, matchmaker_id: int | None = None) -> int:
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

    def _sum(status: str) -> Decimal:
        value = (
            db.query(func.coalesce(func.sum(CommissionLedger.commission_amount), 0))
            .filter(CommissionLedger.matchmaker_id == matchmaker_id, CommissionLedger.status == status)
            .scalar()
        )
        return money(value)

    frozen_d = _sum("frozen")
    available_earned_d = _sum("available")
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
    paid_d = money(withdrawn_paid)
    locked_d = money(withdrawing_locked)
    withdrawable_d = money(available_earned_d - paid_d - locked_d)
    if withdrawable_d < 0:
        withdrawable_d = Decimal("0.00")
    return {
        "total_earned": money(frozen_d + available_earned_d),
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
    receive_qr_url: str = "",
) -> Withdrawal:
    amount_d = money(amount)
    minimum = min_withdrawal_amount(db)
    if amount_d < minimum:
        raise HTTPException(status_code=400, detail=f"最低提现金额为 ¥{minimum:.2f}")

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
        receive_qr_url=(receive_qr_url or "").strip()[:255],
        status="pending",
    )
    db.add(withdrawal)
    db.commit()
    db.refresh(withdrawal)
    return withdrawal
