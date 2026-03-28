"""AetherCommerce — Payments Router"""
import asyncio
import uuid
from datetime import datetime
from typing import List

from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.orm import Session

from database import get_db
from models import Payment, Order, OrderStatus, PaymentStatus, CryptoCurrency, User
from schemas import PaymentCreate, InvoiceResponse, PaymentRead
from routers.auth import get_current_user

# Crypto adapters
from crypto.bitcoin import bitcoin_adapter, lightning_adapter
from crypto.adapters import monero_adapter, stellar_adapter, tether_adapter
from crypto.price_feed import CryptoPriceFeed

router = APIRouter()

# Access the shared price feed (injected at startup via app state in prod)
_price_feed = CryptoPriceFeed()


async def _get_invoice_for_currency(
    payment_id: str,
    currency: CryptoCurrency,
    amount_usd: float,
    order_ref: str,
    prices: dict,
) -> dict:
    """Route to the correct adapter and return invoice data dict."""
    rate = prices.get(currency.value, 1.0)

    if currency == CryptoCurrency.BTC:
        inv = await bitcoin_adapter.create_invoice(payment_id, amount_usd, rate, order_ref)
        return {
            "receive_address": inv.address,
            "invoice_str": inv.payment_uri,
            "qr_data": inv.payment_uri,
            "expires_at": inv.expires_at,
            "amount_crypto": inv.amount_btc,
        }

    if currency == CryptoCurrency.BTC_LN:
        sat = lightning_adapter.usd_to_sat(amount_usd, rate)
        inv = await lightning_adapter.create_invoice(payment_id, sat, memo=f"order-{order_ref}")
        return {
            "receive_address": None,
            "invoice_str": inv.ln_invoice,
            "qr_data": inv.payment_uri,
            "expires_at": inv.expires_at,
            "amount_crypto": inv.amount_btc,
        }

    if currency == CryptoCurrency.XMR:
        inv = await monero_adapter.create_invoice(payment_id, amount_usd, rate, order_ref)
        return {
            "receive_address": inv.address,
            "invoice_str": inv.payment_uri,
            "qr_data": inv.payment_uri,
            "expires_at": inv.expires_at,
            "amount_crypto": inv.amount,
        }

    if currency == CryptoCurrency.XLM:
        inv = await stellar_adapter.create_invoice(payment_id, amount_usd, rate, order_ref)
        return {
            "receive_address": inv.address,
            "invoice_str": inv.payment_uri,
            "qr_data": inv.payment_uri,
            "expires_at": inv.expires_at,
            "amount_crypto": inv.amount,
        }

    if currency in (CryptoCurrency.USDT_ERC20, CryptoCurrency.USDT_TRC20):
        network = "ERC20" if currency == CryptoCurrency.USDT_ERC20 else "TRC20"
        inv = await tether_adapter.create_invoice(payment_id, amount_usd, rate, network, order_ref)
        return {
            "receive_address": inv.address,
            "invoice_str": inv.payment_uri,
            "qr_data": inv.payment_uri,
            "expires_at": inv.expires_at,
            "amount_crypto": inv.amount,
        }

    raise HTTPException(400, f"Unsupported currency: {currency}")


async def _poll_payment(payment_id: str, db: Session):
    """Background: poll for payment confirmation (prod: use webhooks)."""
    for _ in range(20):
        await asyncio.sleep(15)
        payment = db.query(Payment).filter(Payment.id == payment_id).first()
        if not payment or payment.status != PaymentStatus.PENDING:
            return

        try:
            if payment.currency == CryptoCurrency.BTC:
                result = await bitcoin_adapter.check_payment(payment_id)
            elif payment.currency == CryptoCurrency.BTC_LN:
                result = await lightning_adapter.check_payment(payment_id)
            elif payment.currency == CryptoCurrency.XMR:
                result = await monero_adapter.check_payment(payment_id)
            elif payment.currency == CryptoCurrency.XLM:
                result = await stellar_adapter.check_payment(payment_id)
            else:
                result = await tether_adapter.check_payment(payment_id)

            if result.is_confirmed:
                payment.status = PaymentStatus.CONFIRMED
                payment.tx_hash = result.tx_hash
                payment.confirmations = result.confirmations
                payment.confirmed_at = datetime.utcnow()
                # Mark order as paid
                order = db.query(Order).filter(Order.id == payment.order_id).first()
                if order:
                    order.status = OrderStatus.PAID
                db.commit()
                return
        except Exception as e:
            print(f"Payment poll error: {e}")


@router.post("/create-invoice", response_model=InvoiceResponse)
async def create_invoice(
    payload: PaymentCreate,
    bg: BackgroundTasks,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    order = db.query(Order).filter(
        Order.id == payload.order_id, Order.user_id == user.id
    ).first()
    if not order:
        raise HTTPException(404, "Order not found")
    if order.status != OrderStatus.PENDING:
        raise HTTPException(400, "Order is not pending")

    payment_id = str(uuid.uuid4())
    prices = _price_feed.latest_prices
    rate = prices.get(payload.currency.value, 1.0)

    inv_data = await _get_invoice_for_currency(
        payment_id, payload.currency, order.total_usd, order.id[:8], prices
    )

    payment = Payment(
        id=payment_id,
        order_id=order.id,
        currency=payload.currency,
        amount_crypto=inv_data["amount_crypto"],
        amount_usd=order.total_usd,
        exchange_rate=rate,
        receive_address=inv_data.get("receive_address"),
        invoice_str=inv_data.get("invoice_str"),
        expires_at=inv_data.get("expires_at"),
    )
    db.add(payment)
    db.commit()
    db.refresh(payment)

    bg.add_task(_poll_payment, payment_id, db)

    return InvoiceResponse(
        payment_id=payment_id,
        order_id=order.id,
        currency=payload.currency,
        amount_crypto=inv_data["amount_crypto"],
        amount_usd=order.total_usd,
        exchange_rate=rate,
        receive_address=inv_data.get("receive_address"),
        invoice_str=inv_data.get("invoice_str"),
        qr_data=inv_data.get("qr_data"),
        expires_at=inv_data.get("expires_at"),
        status=PaymentStatus.PENDING,
    )


@router.get("/{payment_id}/status", response_model=PaymentRead)
def payment_status(
    payment_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    payment = db.query(Payment).filter(Payment.id == payment_id).first()
    if not payment:
        raise HTTPException(404, "Payment not found")
    return payment


@router.get("/order/{order_id}", response_model=List[PaymentRead])
def order_payments(
    order_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return db.query(Payment).filter(Payment.order_id == order_id).all()
