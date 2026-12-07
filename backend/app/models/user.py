from datetime import datetime
from typing import Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.security import utc_now


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    phone: Mapped[Optional[str]] = mapped_column(String(20), unique=True, index=True, nullable=True)
    wx_openid: Mapped[Optional[str]] = mapped_column(String(64), unique=True, index=True, nullable=True)
    wx_unionid: Mapped[Optional[str]] = mapped_column(String(64), index=True, nullable=True)
    password_hash: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    role: Mapped[str] = mapped_column(String(20), default="user", nullable=False)  # user / admin
    status: Mapped[str] = mapped_column(String(20), default="active", nullable=False)  # active / banned / deactivated

    vip_level: Mapped[int] = mapped_column(Integer, default=0, nullable=False)  # 0普通 1VIP 2SVIP
    vip_expire_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    bonus_match_quota: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    agreed_terms_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    deactivated_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)
    last_active_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    profile: Mapped[Optional["UserProfile"]] = relationship(
        "UserProfile", back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    matchmaker: Mapped[Optional["Matchmaker"]] = relationship(  # type: ignore[name-defined]
        "Matchmaker", back_populates="user", uselist=False
    )


class UserProfile(Base):
    __tablename__ = "user_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), unique=True, index=True, nullable=False)

    nickname: Mapped[str] = mapped_column(String(64), default="新用户", nullable=False)
    gender: Mapped[str] = mapped_column(String(16), default="female", index=True, nullable=False)  # male / female
    birth_year: Mapped[Optional[int]] = mapped_column(Integer, index=True, nullable=True)
    height_cm: Mapped[Optional[int]] = mapped_column(Integer, index=True, nullable=True)
    city: Mapped[str] = mapped_column(String(64), default="", index=True, nullable=False)
    district: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    education: Mapped[str] = mapped_column(String(32), default="", index=True, nullable=False)
    occupation: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    income_range: Mapped[str] = mapped_column(String(32), default="", nullable=False)
    marital_status: Mapped[str] = mapped_column(String(32), default="未婚", nullable=False)
    housing_status: Mapped[str] = mapped_column(String(32), default="", nullable=False)
    car_status: Mapped[str] = mapped_column(String(32), default="", nullable=False)
    bio: Mapped[str] = mapped_column(Text, default="", nullable=False)
    avatar_url: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    photos_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)

    # 择偶意向
    pref_age_min: Mapped[int] = mapped_column(Integer, default=20, nullable=False)
    pref_age_max: Mapped[int] = mapped_column(Integer, default=45, nullable=False)
    pref_height_min: Mapped[int] = mapped_column(Integer, default=155, nullable=False)
    pref_city: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    pref_education: Mapped[str] = mapped_column(String(32), default="", nullable=False)
    pref_desc: Mapped[str] = mapped_column(Text, default="", nullable=False)
    pending_profile_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    has_pending_edit: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # 审核与认证标识（含二期预埋字段）
    profile_audit_status: Mapped[str] = mapped_column(String(20), default="pending", index=True, nullable=False)
    profile_audit_remark: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    is_realname_verified: Mapped[bool] = mapped_column(Boolean, default=False, index=True, nullable=False)
    is_video_ai_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)  # 二期 A-03 预埋
    latitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)  # 二期 A-09 LBS 预埋
    longitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)  # 二期 A-09 LBS 预埋
    completeness_score: Mapped[int] = mapped_column(Integer, default=20, nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)

    user: Mapped["User"] = relationship("User", back_populates="profile")


class RealnameVerification(Base):
    __tablename__ = "realname_verifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    real_name: Mapped[str] = mapped_column(String(64), nullable=False)
    id_card_masked: Mapped[str] = mapped_column(String(32), nullable=False)
    id_card_hash: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    private_image_path: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True, nullable=False)  # pending/approved/rejected
    provider: Mapped[str] = mapped_column(String(32), default="mock", nullable=False)
    remark: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    reviewed_by: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class AuditRecord(Base):
    __tablename__ = "audit_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    target_type: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    target_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    action: Mapped[str] = mapped_column(String(20), nullable=False)  # approved / rejected / resolved
    remark: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    operator_id: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
