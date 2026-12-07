import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.deps import get_current_user
from app.core.security import generate_code
from app.models.commerce import VipOrder, VipPlan
from app.models.user import User
from app.schemas import VipOrderCreateRequest, WechatNotifyRequest
from app.services.commerce import settle_vip_order_payment

router = APIRouter(prefix="/vip", tags=["A-20 VIP 会员特权"])


@router.get("/plans")
def list_vip_plans(db: Session = Depends(get_db)):
    plans = (
        db.query(VipPlan)
        .filter(VipPlan.is_active.is_(True))
        .order_by(VipPlan.sort_order.asc(), VipPlan.id.asc())
        .all()
    )
    return {
        "items": [
            {
                "id": p.id,
                "code": p.code,
                "name": p.name,
                "vip_level": p.vip_level,
                "duration_days": p.duration_days,
                "price": float(p.price),
                "original_price": float(p.original_price),
                "daily_match_limit": p.daily_match_limit,
                "benefits": json.loads(p.benefits_json or "[]"),
            }
            for p in plans
        ]
    }


@router.post("/orders")
def create_vip_order(
    payload: VipOrderCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    plan = db.query(VipPlan).filter(VipPlan.id == payload.plan_id, VipPlan.is_active.is_(True)).first()
    if not plan:
        raise HTTPException(status_code=404, detail="会员套餐不存在或已下架")

    order = VipOrder(
        order_no=generate_code("VIP", 14),
        user_id=current_user.id,
        plan_id=plan.id,
        amount=plan.price,
        pay_channel=payload.pay_channel,
        status="pending",
    )
    db.add(order)
    db.commit()
    db.refresh(order)

    settings = get_settings()
    return {
        "order_no": order.order_no,
        "plan_name": plan.name,
        "amount": float(order.amount),
        "status": order.status,
        "mock_pay_enabled": settings.MOCK_EXTERNAL_SERVICES,
    }


@router.post("/orders/{order_no}/mock-pay")
def mock_pay_order(
    order_no: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    if not settings.MOCK_EXTERNAL_SERVICES:
        raise HTTPException(status_code=403, detail="当前环境未开启沙箱模拟支付")

    order = db.query(VipOrder).filter(VipOrder.order_no == order_no, VipOrder.user_id == current_user.id).first()
    if not order:
        raise HTTPException(status_code=404, detail="订单不存在")

    settled_order, ledger = settle_vip_order_payment(
        db=db,
        order_no=order.order_no,
        wx_transaction_id=generate_code("MOCKWX", 12),
    )
    return {
        "order_no": settled_order.order_no,
        "status": settled_order.status,
        "paid_at": settled_order.paid_at.isoformat() if settled_order.paid_at else None,
        "commission_generated": ledger is not None,
        "commission_amount": float(ledger.commission_amount) if ledger else 0.0,
    }


@router.post("/wechat-notify")
def wechat_pay_notify(payload: WechatNotifyRequest, db: Session = Depends(get_db)):
    """微信支付 v3 异步回调入口（上线后请在此补全微信平台证书验签与 AEAD_AES_256_GCM 解密）。"""
    settled_order, _ = settle_vip_order_payment(
        db=db,
        order_no=payload.order_no,
        wx_transaction_id=payload.wx_transaction_id,
    )
    return {"code": "SUCCESS", "order_no": settled_order.order_no}


@router.get("/orders")
def list_my_orders(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = (
        db.query(VipOrder, VipPlan)
        .join(VipPlan, VipOrder.plan_id == VipPlan.id)
        .filter(VipOrder.user_id == current_user.id)
        .order_by(VipOrder.id.desc())
        .all()
    )
    return {
        "items": [
            {
                "order_no": o.order_no,
                "plan_name": p.name,
                "amount": float(o.amount),
                "pay_channel": o.pay_channel,
                "status": o.status,
                "paid_at": o.paid_at.isoformat() if o.paid_at else None,
                "created_at": o.created_at.isoformat(),
            }
            for o, p in rows
        ]
    }
