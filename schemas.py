"""
AetherCommerce — Pydantic Schemas
Request / response models for all API endpoints.
"""

from __future__ import annotations
from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, EmailStr, Field, validator
from models import CryptoCurrency, OrderStatus, PaymentStatus


# ─────────────────────────────────────────────────────────────────────────────
# Auth
# ─────────────────────────────────────────────────────────────────────────────

class UserCreate(BaseModel):
    email: EmailStr
    username: str = Field(..., min_length=3, max_length=32)
    password: str = Field(..., min_length=8)
    preferred_crypto: Optional[CryptoCurrency] = None


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: str
    username: str
    is_admin: bool


class UserPublic(BaseModel):
    id: str
    username: str
    email: str
    is_admin: bool
    pow_tokens_mined: float
    pow_hash_contrib: float
    preferred_crypto: Optional[CryptoCurrency]
    created_at: datetime

    class Config:
        from_attributes = True


# ─────────────────────────────────────────────────────────────────────────────
# Products
# ─────────────────────────────────────────────────────────────────────────────

class CategoryCreate(BaseModel):
    name: str
    slug: str
    description: str = ""


class CategoryRead(CategoryCreate):
    id: str

    class Config:
        from_attributes = True


class ProductCreate(BaseModel):
    sku: str
    name: str
    description: str = ""
    price_usd: float = Field(..., gt=0)
    stock: int = Field(..., ge=0)
    is_digital: bool = False
    images: List[str] = []
    tags: List[str] = []
    category_id: Optional[str] = None


class ProductRead(ProductCreate):
    id: str
    is_active: bool
    created_at: datetime
    anchor_tx: Optional[str]
    category: Optional[CategoryRead]

    class Config:
        from_attributes = True


class ProductUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    price_usd: Optional[float] = None
    stock: Optional[int] = None
    is_active: Optional[bool] = None
    images: Optional[List[str]] = None
    tags: Optional[List[str]] = None


# ─────────────────────────────────────────────────────────────────────────────
# Orders
# ─────────────────────────────────────────────────────────────────────────────

class CartItem(BaseModel):
    product_id: str
    quantity: int = Field(..., ge=1)


class OrderCreate(BaseModel):
    items: List[CartItem]
    shipping_addr: Optional[Dict[str, Any]] = None
    preferred_currency: CryptoCurrency = CryptoCurrency.BTC


class OrderItemRead(BaseModel):
    id: str
    product_id: str
    quantity: int
    unit_price: float

    class Config:
        from_attributes = True


class OrderRead(BaseModel):
    id: str
    status: OrderStatus
    total_usd: float
    shipping_addr: Optional[Dict[str, Any]]
    created_at: datetime
    updated_at: datetime
    blockchain_anchor: Optional[str]
    items: List[OrderItemRead]

    class Config:
        from_attributes = True


# ─────────────────────────────────────────────────────────────────────────────
# Payments
# ─────────────────────────────────────────────────────────────────────────────

class PaymentCreate(BaseModel):
    order_id: str
    currency: CryptoCurrency


class InvoiceResponse(BaseModel):
    payment_id: str
    order_id: str
    currency: CryptoCurrency
    amount_crypto: float
    amount_usd: float
    exchange_rate: float
    receive_address: Optional[str]
    invoice_str: Optional[str]          # LN invoice / payment URI
    qr_data: Optional[str]              # data for QR generation
    expires_at: Optional[datetime]
    status: PaymentStatus


class PaymentRead(BaseModel):
    id: str
    order_id: str
    currency: CryptoCurrency
    amount_crypto: float
    amount_usd: float
    exchange_rate: float
    status: PaymentStatus
    tx_hash: Optional[str]
    confirmations: int
    confirmed_at: Optional[datetime]
    created_at: datetime

    class Config:
        from_attributes = True


# ─────────────────────────────────────────────────────────────────────────────
# PoW
# ─────────────────────────────────────────────────────────────────────────────

class PoWSessionStart(BaseModel):
    user_id: Optional[str] = None
    session_key: Optional[str] = None      # anonymous sessions get a random key


class PoWSessionRead(BaseModel):
    id: str
    session_key: str
    hash_rate: float
    total_hashes: float
    tokens_earned: float
    started_at: datetime
    last_seen: datetime
    is_active: bool

    class Config:
        from_attributes = True


class PoWShareSubmit(BaseModel):
    session_key: str
    nonce: str
    hash_result: str
    block_template_id: str


class PoWNetworkStats(BaseModel):
    total_sessions: int
    active_sessions: int
    network_hash_rate: float          # MH/s
    total_tokens_issued: float
    current_difficulty: int
    last_block_time: Optional[datetime]
    hosting_uptime_pct: float


# ─────────────────────────────────────────────────────────────────────────────
# Admin / Analytics
# ─────────────────────────────────────────────────────────────────────────────

class AdminStats(BaseModel):
    total_users: int
    total_orders: int
    total_revenue_usd: float
    pending_payments: int
    revenue_by_crypto: Dict[str, float]
    orders_by_status: Dict[str, int]
    pow_stats: PoWNetworkStats


class PriceUpdate(BaseModel):
    """Live price feed payload."""
    BTC: float
    BTC_LN: float
    USDT_ERC20: float
    USDT_TRC20: float
    XMR: float
    XLM: float
    updated_at: datetime
