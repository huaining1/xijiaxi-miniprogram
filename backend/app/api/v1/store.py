import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.deps import get_current_user
from app.core.security import generate_code
from app.models.commerce import Order, ProductPlan, UserMatchPack
from app.models.user import User
from app.schemas import OrderCreateRequest, WechatNotifyRequest
from app.services.commerce import create_pending_order, settle_order_payment

router = APIRouter(prefix="/store", tags=["A-20 会员与牵线次卡"])


def serialize_plan(plan: ProductPlan) -> dict:
    try:
        benefits = json.loads(plan.benefits_json or "[]")
    except json.JSONDecodeError:
        benefits = []
    return {
        "id": plan.id,
        "code": plan.code,
        "name": plan.name,
        "plan_type": plan.plan_type,
        "vip_level": plan.vip_level,
        "duration_days": plan.duration_days,
        "price": float(plan.price),
        "original_price": float(plan.original_price),
        "daily_match_limit": plan.daily_match_limit,
        "pack_count": plan.pack_count,
        "benefits": benefits,
        "is_active": plan.is_active,
        "sort_order": plan.sort_order,
    }


def build_pay_result(db: Session, order: Order, ledger) -> dict:
    user = db.get(User, order.user_id)
    pack = db.query(UserMatchPack).filter(UserMatchPack.order_no == order.order_no).first()
    active_ledger = ledger if ledger and ledger.status != "reversed" else None
    return {
        "order_no": order.order_no,
        "status": order.status,
        "order_type": order.order_type,
        "amount": float(order.amount),
        "paid_at": order.paid_at.isoformat() if order.paid_at else None,
        "commission_generated": active_ledger is not None,
        "commission_amount": float(active_ledger.commission_amount) if active_ledger else 0.0,
        "vip_expire_at": user.vip_expire_at.isoformat() if user and user.vip_expire_at else None,
        "pack_remaining": pack.remaining_count if pack else None,
    }


@router.get("/plans")
def list_store_plans(db: Session = Depends(get_db)):
    plans = (
        db.query(ProductPlan)
        .filter(ProductPlan.is_active.is_(True))
        .order_by(ProductPlan.sort_order.asc(), ProductPlan.id.asc())
        .all()
    )
    return {"items": [serialize_plan(p) for p in plans]}


@router.post("/orders")
def create_store_order(
    payload: OrderCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    order, plan = create_pending_order(db, current_user, payload.plan_id, payload.pay_channel)
    settings = get_settings()
    return {
        "order_no": order.order_no,
        "plan_name": plan.name,
        "plan_code": plan.code,
        "order_type": order.order_type,
        "amount": float(order.amount),
        "status": order.status,
        "mock_pay_enabled": settings.MOCK_EXTERNAL_SERVICES,
    }


@router.post("/orders/{order_no}/mock-pay")
def mock_pay_store_order(
    order_no: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    if not settings.MOCK_EXTERNAL_SERVICES:
        raise HTTPException(status_code=403, detail="当前环境未开启沙箱模拟支付")
    order, ledger = settle_order_payment(
        db,
        order_no,
        generate_code("MOCKWX", 12),
        user_id=current_user.id,
    )
    return build_pay_result(db, order, ledger)


@router.post("/wechat-notify")
def store_wechat_notify(payload: WechatNotifyRequest, db: Session = Depends(get_db)):
    order, _ledger = settle_order_payment(db, payload.order_no, payload.wx_transaction_id)
    return {"code": "SUCCESS", "order_no": order.order_no, "status": order.status}


@router.get("/orders")
def list_store_orders(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = (
        db.query(Order, ProductPlan)
        .join(ProductPlan, Order.plan_id == ProductPlan.id)
        .filter(Order.user_id == current_user.id)
        .order_by(Order.id.desc())
        .all()
    )
    return {
        "items": [
            {
                "order_no": order.order_no,
                "plan_name": plan.name,
                "plan_code": plan.code,
                "order_type": order.order_type,
                "amount": float(order.amount),
                "pay_channel": order.pay_channel,
                "status": order.status,
                "paid_at": order.paid_at.isoformat() if order.paid_at else None,
                "refunded_at": order.refunded_at.isoformat() if order.refunded_at else None,
                "created_at": order.created_at.isoformat(),
            }
            for order, plan in rows
        ]
    }
