"""AetherCommerce — Orders Router"""
from typing import List
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.orm import Session

from database import get_db
from models import Order, OrderItem, Product, OrderStatus, User
from schemas import OrderCreate, OrderRead
from routers.auth import get_current_user

router = APIRouter()


def _anchor_to_blockchain(order_id: str):
    """Background task: timestamp order hash on-chain (stub)."""
    import hashlib, time
    h = hashlib.sha256(f"{order_id}{time.time()}".encode()).hexdigest()
    # In production: submit OP_RETURN tx on Bitcoin or memo tx on Stellar
    print(f"[blockchain anchor] order={order_id} hash={h}")


@router.post("/", response_model=OrderRead)
def create_order(
    payload: OrderCreate,
    bg: BackgroundTasks,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    total = 0.0
    items = []
    for ci in payload.items:
        product = db.query(Product).filter(Product.id == ci.product_id).first()
        if not product or not product.is_active:
            raise HTTPException(404, f"Product {ci.product_id} not found")
        if product.stock < ci.quantity and not product.is_digital:
            raise HTTPException(400, f"Insufficient stock for {product.name}")
        total += product.price_usd * ci.quantity
        items.append(OrderItem(
            product_id=ci.product_id,
            quantity=ci.quantity,
            unit_price=product.price_usd,
        ))
        if not product.is_digital:
            product.stock -= ci.quantity

    order = Order(
        user_id=user.id,
        total_usd=round(total, 2),
        shipping_addr=payload.shipping_addr,
        items=items,
    )
    db.add(order)
    db.commit()
    db.refresh(order)

    # Optional blockchain timestamp
    bg.add_task(_anchor_to_blockchain, order.id)
    return order


@router.get("/", response_model=List[OrderRead])
def list_orders(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return db.query(Order).filter(Order.user_id == user.id).all()


@router.get("/{order_id}", response_model=OrderRead)
def get_order(
    order_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    order = db.query(Order).filter(
        Order.id == order_id, Order.user_id == user.id
    ).first()
    if not order:
        raise HTTPException(404, "Order not found")
    return order
