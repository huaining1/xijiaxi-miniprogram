from datetime import datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.security import utc_now


class VipPlan(Base):
    __tablename__ = "vip_plans"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    vip_level: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    duration_days: Mapped[int] = mapped_column(Integer, nullable=False)
    price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    original_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    daily_match_limit: Mapped[int] = mapped_column(Integer, default=20, nullable=False)
    benefits_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class VipOrder(Base):
    __tablename__ = "vip_orders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_no: Mapped[str] = mapped_column(String(40), unique=True, index=True, nullable=False)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    plan_id: Mapped[int] = mapped_column(Integer, ForeignKey("vip_plans.id"), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    pay_channel: Mapped[str] = mapped_column(String(20), default="wechat", nullable=False)  # wechat / mock
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True, nullable=False)  # pending/paid/refunded/closed
    wx_transaction_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    paid_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class Matchmaker(Base):
    __tablename__ = "matchmakers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), unique=True, index=True, nullable=False)
    invite_code: Mapped[str] = mapped_column(String(24), unique=True, index=True, nullable=False)

    # 1=热心红娘(一期) 2=线上红娘合伙人(二期) 3=实体店服务红娘合伙人(三期)
    level: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    commission_rate: Mapped[Decimal] = mapped_column(Numeric(5, 4), default=Decimal("0.1500"), nullable=False)
    parent_matchmaker_id: Mapped[Optional[int]] = mapped_column(Integer, index=True, nullable=True)  # 三期 B-17 预埋

    status: Mapped[str] = mapped_column(String(20), default="pending", index=True, nullable=False)  # pending/approved/rejected/frozen
    real_name: Mapped[str] = mapped_column(String(64), nullable=False)
    wechat_id: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    city: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    intro: Mapped[str] = mapped_column(Text, default="", nullable=False)
    audit_remark: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    approved_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)

    user = relationship("User", back_populates="matchmaker")


class InviteRelation(Base):
    __tablename__ = "invite_relations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    inviter_user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    inviter_matchmaker_id: Mapped[int] = mapped_column(Integer, ForeignKey("matchmakers.id"), index=True, nullable=False)
    invitee_user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), unique=True, index=True, nullable=False)
    channel: Mapped[str] = mapped_column(String(24), default="link", nullable=False)  # link / qrcode / poster
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class CommissionLedger(Base):
    __tablename__ = "commission_ledgers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    matchmaker_id: Mapped[int] = mapped_column(Integer, ForeignKey("matchmakers.id"), index=True, nullable=False)
    order_no: Mapped[str] = mapped_column(String(40), index=True, nullable=False)
    order_type: Mapped[str] = mapped_column(String(24), default="vip", nullable=False)  # vip / service
    buyer_user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    order_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    commission_rate: Mapped[Decimal] = mapped_column(Numeric(5, 4), nullable=False)
    commission_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    level_type: Mapped[str] = mapped_column(String(20), default="direct", nullable=False)  # direct / team
    status: Mapped[str] = mapped_column(String(20), default="frozen", index=True, nullable=False)  # frozen / available / reversed
    freeze_until: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    settled_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class Withdrawal(Base):
    __tablename__ = "withdrawals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    withdraw_no: Mapped[str] = mapped_column(String(40), unique=True, index=True, nullable=False)
    matchmaker_id: Mapped[int] = mapped_column(Integer, ForeignKey("matchmakers.id"), index=True, nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    channel: Mapped[str] = mapped_column(String(20), default="wechat", nullable=False)  # wechat / alipay / bank
    account_info: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True, nullable=False)  # pending/approved/paid/rejected
    audit_remark: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    reviewed_by: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    paid_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
