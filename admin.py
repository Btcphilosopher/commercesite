"""AetherCommerce — Admin Router"""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func

from database import get_db
from models import User, Order, Payment, PaymentStatus, OrderStatus
from schemas import AdminStats
from routers.auth import require_admin
from pow.token_system import PoWTokenSystem

router = APIRouter()
_pow = PoWTokenSystem()   # injected properly via app state in prod


@router.get("/stats", response_model=AdminStats)
async def admin_stats(
    db: Session = Depends(get_db),
    _admin = Depends(require_admin),
):
    total_users  = db.query(func.count(User.id)).scalar()
    total_orders = db.query(func.count(Order.id)).scalar()

    revenue = db.query(func.sum(Payment.amount_usd)).filter(
        Payment.status == PaymentStatus.CONFIRMED
    ).scalar() or 0.0

    pending_payments = db.query(func.count(Payment.id)).filter(
        Payment.status == PaymentStatus.PENDING
    ).scalar()

    rev_by_crypto = dict(
        db.query(Payment.currency, func.sum(Payment.amount_usd))
        .filter(Payment.status == PaymentStatus.CONFIRMED)
        .group_by(Payment.currency)
        .all()
    )

    orders_by_status = dict(
        db.query(Order.status, func.count(Order.id))
        .group_by(Order.status)
        .all()
    )

    pow_stats = await _pow.get_stats()

    return AdminStats(
        total_users=total_users,
        total_orders=total_orders,
        total_revenue_usd=round(revenue, 2),
        pending_payments=pending_payments,
        revenue_by_crypto={str(k): v for k, v in rev_by_crypto.items()},
        orders_by_status={str(k): v for k, v in orders_by_status.items()},
        pow_stats=pow_stats,
    )
