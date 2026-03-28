"""
AetherCommerce — Database Models
Full e-commerce schema: users, products, orders, payments, PoW tokens.
"""

from __future__ import annotations
import uuid
from datetime import datetime
from sqlalchemy import (
    Column, String, Integer, Float, Boolean,
    DateTime, ForeignKey, Text, JSON, Enum as SAEnum
)
from sqlalchemy.orm import relationship
import enum

from database import Base


# ─────────────────────────────────────────────────────────────────────────────
# Enums
# ─────────────────────────────────────────────────────────────────────────────

class CryptoCurrency(str, enum.Enum):
    BTC        = "BTC"        # Bitcoin on-chain
    BTC_LN     = "BTC_LN"    # Bitcoin Lightning
    USDT_ERC20 = "USDT_ERC20"
    USDT_TRC20 = "USDT_TRC20"
    XMR        = "XMR"
    XLM        = "XLM"
    AETHER     = "AETHER"    # Native PoW token


class OrderStatus(str, enum.Enum):
    PENDING    = "pending"
    PAID       = "paid"
    PROCESSING = "processing"
    SHIPPED    = "shipped"
    DELIVERED  = "delivered"
    CANCELLED  = "cancelled"
    REFUNDED   = "refunded"


class PaymentStatus(str, enum.Enum):
    PENDING   = "pending"
    CONFIRMED = "confirmed"
    EXPIRED   = "expired"
    FAILED    = "failed"


# ─────────────────────────────────────────────────────────────────────────────
# User
# ─────────────────────────────────────────────────────────────────────────────

class User(Base):
    __tablename__ = "users"

    id            = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    email         = Column(String, unique=True, index=True, nullable=False)
    username      = Column(String, unique=True, index=True, nullable=False)
    hashed_pw     = Column(String, nullable=False)
    is_admin      = Column(Boolean, default=False)
    is_active     = Column(Boolean, default=True)
    created_at    = Column(DateTime, default=datetime.utcnow)
    # PoW contribution tracking
    pow_tokens_mined  = Column(Float, default=0.0)
    pow_hash_contrib  = Column(Float, default=0.0)   # total GH contributed
    # Preferred payment method
    preferred_crypto  = Column(SAEnum(CryptoCurrency), nullable=True)

    orders        = relationship("Order", back_populates="user")
    wallets       = relationship("UserWallet", back_populates="user")
    pow_sessions  = relationship("PoWSession", back_populates="user")


class UserWallet(Base):
    """Per-user receiving addresses for each supported crypto."""
    __tablename__ = "user_wallets"

    id         = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id    = Column(String, ForeignKey("users.id"))
    currency   = Column(SAEnum(CryptoCurrency), nullable=False)
    address    = Column(String, nullable=False)   # public receive address
    label      = Column(String, default="")
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="wallets")


# ─────────────────────────────────────────────────────────────────────────────
# Product Catalog
# ─────────────────────────────────────────────────────────────────────────────

class Category(Base):
    __tablename__ = "categories"

    id          = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name        = Column(String, unique=True, nullable=False)
    slug        = Column(String, unique=True, index=True)
    description = Column(Text, default="")

    products = relationship("Product", back_populates="category")


class Product(Base):
    __tablename__ = "products"

    id              = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    sku             = Column(String, unique=True, index=True)
    name            = Column(String, nullable=False)
    description     = Column(Text, default="")
    price_usd       = Column(Float, nullable=False)         # canonical fiat price
    stock           = Column(Integer, default=0)
    is_digital      = Column(Boolean, default=False)        # Lightning micropayments OK
    images          = Column(JSON, default=list)            # list of image URLs
    tags            = Column(JSON, default=list)
    is_active       = Column(Boolean, default=True)
    created_at      = Column(DateTime, default=datetime.utcnow)
    category_id     = Column(String, ForeignKey("categories.id"), nullable=True)
    # Blockchain order timestamping (optional)
    anchor_tx       = Column(String, nullable=True)         # BTC/XLM tx hash

    category   = relationship("Category", back_populates="products")
    order_items = relationship("OrderItem", back_populates="product")


# ─────────────────────────────────────────────────────────────────────────────
# Orders
# ─────────────────────────────────────────────────────────────────────────────

class Order(Base):
    __tablename__ = "orders"

    id              = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id         = Column(String, ForeignKey("users.id"))
    status          = Column(SAEnum(OrderStatus), default=OrderStatus.PENDING)
    total_usd       = Column(Float, nullable=False)
    shipping_addr   = Column(JSON, nullable=True)          # null for digital orders
    created_at      = Column(DateTime, default=datetime.utcnow)
    updated_at      = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    # Blockchain proof-of-purchase
    blockchain_anchor = Column(String, nullable=True)      # timestamped tx hash
    notes             = Column(Text, default="")

    user     = relationship("User", back_populates="orders")
    items    = relationship("OrderItem", back_populates="order")
    payments = relationship("Payment", back_populates="order")


class OrderItem(Base):
    __tablename__ = "order_items"

    id          = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    order_id    = Column(String, ForeignKey("orders.id"))
    product_id  = Column(String, ForeignKey("products.id"))
    quantity    = Column(Integer, nullable=False, default=1)
    unit_price  = Column(Float, nullable=False)   # snapshot at time of order

    order   = relationship("Order", back_populates="items")
    product = relationship("Product", back_populates="order_items")


# ─────────────────────────────────────────────────────────────────────────────
# Payments
# ─────────────────────────────────────────────────────────────────────────────

class Payment(Base):
    __tablename__ = "payments"

    id              = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    order_id        = Column(String, ForeignKey("orders.id"))
    currency        = Column(SAEnum(CryptoCurrency), nullable=False)
    amount_crypto   = Column(Float, nullable=False)
    amount_usd      = Column(Float, nullable=False)
    exchange_rate   = Column(Float, nullable=False)         # USD per 1 unit at time of payment
    status          = Column(SAEnum(PaymentStatus), default=PaymentStatus.PENDING)
    # Invoice / address details
    receive_address = Column(String, nullable=True)
    invoice_str     = Column(Text, nullable=True)           # LN invoice / payment URI
    tx_hash         = Column(String, nullable=True)         # on-chain confirmation
    confirmations   = Column(Integer, default=0)
    expires_at      = Column(DateTime, nullable=True)
    confirmed_at    = Column(DateTime, nullable=True)
    created_at      = Column(DateTime, default=datetime.utcnow)
    # Raw provider response for auditability
    provider_meta   = Column(JSON, default=dict)

    order = relationship("Order", back_populates="payments")


# ─────────────────────────────────────────────────────────────────────────────
# Proof-of-Work Token System
# ─────────────────────────────────────────────────────────────────────────────

class PoWBlock(Base):
    """Mined PoW blocks — lightweight chain for token issuance."""
    __tablename__ = "pow_blocks"

    id            = Column(Integer, primary_key=True, autoincrement=True)
    block_hash    = Column(String, unique=True, index=True, nullable=False)
    prev_hash     = Column(String, nullable=False)
    miner_id      = Column(String, ForeignKey("users.id"), nullable=True)
    miner_addr    = Column(String, nullable=True)     # anonymous mining address
    nonce         = Column(String, nullable=False)
    difficulty    = Column(Integer, nullable=False)
    tokens_issued = Column(Float, nullable=False)
    timestamp     = Column(DateTime, default=datetime.utcnow)


class PoWSession(Base):
    """Active/historical mining sessions per user."""
    __tablename__ = "pow_sessions"

    id           = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id      = Column(String, ForeignKey("users.id"), nullable=True)
    session_key  = Column(String, unique=True, index=True, nullable=False)
    hash_rate    = Column(Float, default=0.0)    # MH/s
    total_hashes = Column(Float, default=0.0)
    tokens_earned = Column(Float, default=0.0)
    started_at   = Column(DateTime, default=datetime.utcnow)
    last_seen    = Column(DateTime, default=datetime.utcnow)
    is_active    = Column(Boolean, default=True)

    user = relationship("User", back_populates="pow_sessions")
