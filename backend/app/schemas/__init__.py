from datetime import datetime
from decimal import Decimal
from typing import Literal, Optional

from pydantic import BaseModel, Field


# ---------- Auth ----------
class RegisterRequest(BaseModel):
    phone: str = Field(..., min_length=11, max_length=20)
    password: str = Field(..., min_length=6, max_length=64)
    nickname: str = Field(default="新用户", min_length=1, max_length=32)
    gender: Literal["male", "female"] = "female"
    invite_code: Optional[str] = None
    channel: Literal["link", "qrcode", "poster"] = "link"


class LoginRequest(BaseModel):
    phone: str = Field(..., min_length=11, max_length=20)
    password: str = Field(..., min_length=6, max_length=64)


class WxLoginRequest(BaseModel):
    code: str = Field(..., min_length=1, max_length=128)
    nickname: Optional[str] = None
    gender: Optional[Literal["male", "female"]] = None
    invite_code: Optional[str] = None
    channel: Literal["link", "qrcode", "poster"] = "link"


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: int
    role: str
    is_new_user: bool = False


# ---------- Profile & Realname ----------
class ProfileUpdateRequest(BaseModel):
    nickname: Optional[str] = Field(default=None, min_length=1, max_length=32)
    gender: Optional[Literal["male", "female"]] = None
    birth_year: Optional[int] = Field(default=None, ge=1950, le=2010)
    height_cm: Optional[int] = Field(default=None, ge=130, le=230)
    city: Optional[str] = Field(default=None, max_length=64)
    district: Optional[str] = Field(default=None, max_length=64)
    education: Optional[str] = Field(default=None, max_length=32)
    occupation: Optional[str] = Field(default=None, max_length=64)
    income_range: Optional[str] = Field(default=None, max_length=32)
    marital_status: Optional[str] = Field(default=None, max_length=32)
    housing_status: Optional[str] = Field(default=None, max_length=32)
    car_status: Optional[str] = Field(default=None, max_length=32)
    bio: Optional[str] = Field(default=None, max_length=500)
    avatar_url: Optional[str] = Field(default=None, max_length=255)
    photos: Optional[list[str]] = None
    pref_age_min: Optional[int] = Field(default=None, ge=18, le=80)
    pref_age_max: Optional[int] = Field(default=None, ge=18, le=80)
    pref_height_min: Optional[int] = Field(default=None, ge=130, le=230)
    pref_city: Optional[str] = Field(default=None, max_length=64)
    pref_education: Optional[str] = Field(default=None, max_length=32)
    pref_desc: Optional[str] = Field(default=None, max_length=500)


class RealnameSubmitRequest(BaseModel):
    real_name: str = Field(..., min_length=2, max_length=32)
    id_card: str = Field(..., min_length=15, max_length=20)
    front_image_url: str = Field(default="", max_length=255)


# ---------- Social & Chat ----------
class MatchCreateRequest(BaseModel):
    to_user_id: int
    greeting: str = Field(default="你好，看了你的资料很投缘，希望能进一步认识～", max_length=200)


class MatchRespondRequest(BaseModel):
    action: Literal["accept", "reject"]


class ChatSendRequest(BaseModel):
    msg_type: Literal["text", "image"] = "text"
    content: str = Field(..., min_length=1, max_length=2000)


class ReportCreateRequest(BaseModel):
    target_user_id: int
    reason: str = Field(..., min_length=2, max_length=64)
    detail: str = Field(default="", max_length=500)
    evidence_urls: list[str] = Field(default_factory=list)


# ---------- VIP ----------
class VipOrderCreateRequest(BaseModel):
    plan_id: int
    pay_channel: Literal["wechat", "mock"] = "mock"


class WechatNotifyRequest(BaseModel):
    order_no: str
    wx_transaction_id: str


# ---------- Matchmaker ----------
class MatchmakerApplyRequest(BaseModel):
    real_name: str = Field(..., min_length=2, max_length=32)
    wechat_id: str = Field(..., min_length=2, max_length=64)
    city: str = Field(..., min_length=2, max_length=64)
    intro: str = Field(default="", max_length=500)


class BindInviteRequest(BaseModel):
    invite_code: str = Field(..., min_length=4, max_length=24)
    channel: Literal["link", "qrcode", "poster"] = "link"


class WithdrawalCreateRequest(BaseModel):
    amount: Decimal = Field(..., gt=Decimal("0"))
    channel: Literal["wechat", "alipay", "bank"] = "wechat"
    account_info: str = Field(..., min_length=2, max_length=200)


# ---------- Admin ----------
class AuditDecisionRequest(BaseModel):
    action: Literal["approved", "rejected"]
    remark: str = Field(default="", max_length=255)


class MatchmakerAuditRequest(BaseModel):
    action: Literal["approved", "rejected"]
    level: int = Field(default=1, ge=1, le=3)
    commission_rate: Decimal = Field(default=Decimal("0.1500"), ge=Decimal("0.1000"), le=Decimal("0.3000"))
    remark: str = Field(default="", max_length=255)


class WithdrawalAuditRequest(BaseModel):
    action: Literal["approved", "paid", "rejected"]
    remark: str = Field(default="", max_length=255)


class ReportHandleRequest(BaseModel):
    action: Literal["resolved", "dismissed"]
    ban_target_user: bool = False
    remark: str = Field(default="", max_length=255)


class TimestampSchema(BaseModel):
    created_at: datetime
