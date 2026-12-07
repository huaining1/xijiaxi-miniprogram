from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.deps import get_current_user
from app.core.security import generate_code
from app.models.commerce import Order, ProductPlan
from app.models.user import User
from app.schemas import VipOrderCreateRequest, WechatNotifyRequest
from app.services.commerce import create_pending_order, settle_order_payment
from app.api.v1.store import build_pay_result, serialize_plan

router = APIRouter(prefix="/vip", tags=["A-20 VIP 会员特权"])


@router.get("/plans")
def list_vip_plans(db: Session = Depends(get_db)):
    plans = (
        db.query(ProductPlan)
        .filter(ProductPlan.is_active.is_(True), ProductPlan.plan_type == "vip")
        .order_by(ProductPlan.sort_order.asc(), ProductPlan.id.asc())
        .all()
    )
    return {"items": [serialize_plan(p) for p in plans]}


@router.post("/orders")
def create_vip_order(
    payload: VipOrderCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    order, plan = create_pending_order(
        db, current_user, payload.plan_id, payload.pay_channel, plan_type="vip"
    )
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
def mock_pay_order(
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
def wechat_pay_notify(payload: WechatNotifyRequest, db: Session = Depends(get_db)):
    order, _ledger = settle_order_payment(db, payload.order_no, payload.wx_transaction_id)
    return {"code": "SUCCESS", "order_no": order.order_no, "status": order.status}


@router.get("/orders")
def list_my_orders(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = (
        db.query(Order, ProductPlan)
        .join(ProductPlan, Order.plan_id == ProductPlan.id)
        .filter(Order.user_id == current_user.id, Order.order_type == "vip")
        .order_by(Order.id.desc())
        .all()
    )
    return {
        "items": [
            {
                "order_no": order.order_no,
                "plan_name": plan.name,
                "amount": float(order.amount),
                "pay_channel": order.pay_channel,
                "status": order.status,
                "paid_at": order.paid_at.isoformat() if order.paid_at else None,
                "created_at": order.created_at.isoformat(),
            }
            for order, plan in rows
        ]
    }
