# ⬡ AetherCommerce

> **Anglo-futurist, sovereign, multi-crypto e-commerce platform with PoW hosting**

AetherCommerce is a complete reference implementation of a decentralised e-commerce
stack. It accepts Bitcoin (on-chain + Lightning), Monero, Stellar Lumens, Tether
(ERC-20 & TRC-20), and native AETHER tokens mined via a built-in proof-of-work system.

---

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────┐
│  FRONTEND (React 18 · Framer Motion · Three.js)             │
│  Anglo-futurist SPA · Live price ticker · PoW visualiser    │
└──────────────────────┬──────────────────────────────────────┘
                       │ HTTP / WebSocket
┌──────────────────────▼──────────────────────────────────────┐
│  API LAYER (FastAPI · Pydantic v2 · JWT Auth)               │
│  /auth  /products  /orders  /payments  /pow  /admin         │
└──────┬──────────────┬───────────────┬────────────────────────┘
       │              │               │
┌──────▼──────┐ ┌────▼──────┐ ┌─────▼───────────────────────┐
│  PostgreSQL  │ │  SQLite   │ │  CRYPTO ADAPTERS             │
│  (prod)      │ │  (dev)    │ │  Bitcoin RPC · LND           │
└─────────────┘ └───────────┘ │  Monero Wallet RPC           │
                               │  Stellar Horizon API         │
                               │  Etherscan (USDT ERC-20)     │
                               └────────────────────────────── ┘
┌─────────────────────────────────────────────────────────────┐
│  PoW TOKEN SYSTEM                                           │
│  SHA-256 chain · Browser mining · Difficulty retarget       │
│  AETHER token issuance · Hosting mode fallback              │
└─────────────────────────────────────────────────────────────┘
```

---

## Features

### 🪙 Multi-Crypto Payments
| Currency | Network | Settlement | Notes |
|----------|---------|------------|-------|
| Bitcoin  | On-chain | 1 confirmation | Bitcoin Core RPC |
| Bitcoin  | Lightning | Instant | LND REST API |
| Monero   | XMR | 10 confirmations | Privacy-native |
| Stellar  | XLM | ~5 seconds | Memo-matched payments |
| Tether   | ERC-20 | ~12 blocks | Etherscan verification |
| Tether   | TRC-20 | ~19 blocks | Tron network |
| AETHER   | Native PoW | Instant | Mine on the site |

### ⛏ Proof-of-Work Hosting
- SHA-256 mining in-browser (JavaScript worker)
- Auto difficulty retarget every 10 blocks
- Bitcoin-style reward halving (every 210 blocks)
- PoW hosting mode activates when ≥ 3 miners are active
- Falls back to standard server hosting below threshold

### 🏪 Full E-Commerce Stack
- Product catalogue with categories, search, and inventory
- Shopping cart → checkout → crypto invoice → order tracking
- User accounts with JWT authentication
- Admin dashboard with analytics and payment reconciliation
- Optional blockchain timestamping of orders (OP_RETURN / Stellar memo)

### 🎨 Anglo-Futurist UI
- Particle field canvas background
- Custom magnetic cursor with cyan glow
- Glitch text animations
- Live price ticker scrolling banner
- Real-time PoW stats (animated counters)
- Diagonal SVG accents and hex grid overlays

---

## Quick Start

### Development (SQLite, dev mode)

```bash
# 1. Clone
git clone https://github.com/aethercommerce/platform
cd platform

# 2. Backend
cd backend
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp ../.env.example ../.env          # edit as needed
uvicorn main:app --reload
# API docs: http://localhost:8000/api/docs

# 3. Frontend (new terminal)
cd frontend
npm install
npm run dev
# UI: http://localhost:3000

# 4. Seed sample data
cd examples
python demo.py seed

# 5. Run tests
cd backend
pytest tests/ -v
```

### Docker Compose (full stack)

```bash
cp .env.example .env
# Edit .env — set JWT_SECRET, DB passwords, crypto node URLs

docker-compose up -d
# Backend: http://localhost:8000/api/docs
# Frontend: http://localhost:3000
```

### Production (with TLS via Traefik)

```bash
docker-compose --profile production up -d
```

---

## Example Scripts

```bash
# Seed database with products + admin account
python examples/demo.py seed

# Create an order and generate invoices for all currencies
python examples/demo.py order

# Poll payment status
python examples/demo.py track <payment_id>

# Run a CPU mining demo (200k hashes)
python examples/demo.py mine

# Show live crypto prices from the API
python examples/demo.py prices
```

---

## API Reference

Full OpenAPI docs available at `/api/docs` (Swagger UI) and `/api/redoc`.

### Key endpoints

```
POST /api/auth/register           — Create account
POST /api/auth/token              — Login (JWT)
GET  /api/auth/me                 — Current user

GET  /api/products/               — List products (search, filter)
POST /api/products/               — Create product (admin)
GET  /api/products/{id}           — Get product

POST /api/orders/                 — Create order
GET  /api/orders/                 — My orders
GET  /api/orders/{id}             — Order detail

POST /api/payments/create-invoice — Generate crypto invoice
GET  /api/payments/{id}/status    — Check payment status

GET  /api/pow/stats               — Network hash rate, uptime
POST /api/pow/session/start       — Start mining session
POST /api/pow/session/submit      — Submit share/block
POST /api/pow/session/heartbeat   — Update session heartbeat
GET  /api/pow/chain/tip           — Latest mined block

GET  /api/network/stats           — Combined PoW + price data
GET  /api/admin/stats             — Admin analytics (admin only)
```

---

## Adding a New Cryptocurrency

1. Create `backend/crypto/<yourcoin>.py` implementing `create_invoice()` and `check_payment()`
2. Add the currency to `models.CryptoCurrency` enum
3. Register the adapter in `routers/payments.py::_get_invoice_for_currency()`
4. Add the price feed entry in `crypto/price_feed.py`
5. Add the UI card in the frontend `CRYPTOS` array

---

## Environment Variables

See `.env.example` for the full list. Key variables:

| Variable | Default | Description |
|----------|---------|-------------|
| `DEV_MODE` | `true` | Uses stubs instead of real crypto nodes |
| `JWT_SECRET` | (required) | 64-char random string for JWT signing |
| `DATABASE_URL` | SQLite | PostgreSQL URL for production |
| `BTC_NODE_URL` | `localhost:8332` | Bitcoin Core RPC URL |
| `LND_URL` | `localhost:8080` | LND REST API URL |
| `XMR_WALLET_RPC` | `localhost:18082` | Monero wallet RPC URL |
| `STELLAR_RECEIVE_ADDR` | (required) | Your Stellar receiving address |
| `POW_INITIAL_DIFFICULTY` | `4` | Leading zeros required for PoW |
| `POW_MIN_SESSIONS` | `3` | Minimum miners for PoW hosting mode |

---

## Modular Design

```
backend/
├── main.py               ← FastAPI app, lifespan, middleware
├── database.py           ← SQLAlchemy engine + session
├── models.py             ← All DB models (User, Product, Order, Payment, PoW*)
├── schemas.py            ← Pydantic request/response schemas
├── crypto/
│   ├── bitcoin.py        ← Bitcoin on-chain + Lightning adapters
│   ├── adapters.py       ← Monero, Stellar, Tether adapters
│   └── price_feed.py     ← CoinGecko live price polling
├── pow/
│   └── token_system.py   ← PoW chain, sessions, difficulty retarget
├── routers/
│   ├── auth.py           ← JWT auth routes
│   ├── products.py       ← Product + category routes
│   ├── orders.py         ← Order creation + tracking
│   ├── payments.py       ← Invoice generation + payment polling
│   ├── admin.py          ← Analytics dashboard
│   └── pow_router.py     ← Mining session + share submission
└── tests/
    └── test_aethercommerce.py

frontend/src/
└── App.jsx               ← Complete SPA (all pages, components, hooks)
```

---

## Security Considerations

- All crypto amounts validated server-side; never trust client-submitted amounts
- Payment polling uses database IDs not wallet addresses for privacy
- XMR uses integrated addresses for payment matching (no on-chain linkability)
- JWT tokens expire after 60 minutes by default
- Admin endpoints require `is_admin=True` flag enforced server-side
- Webhook signatures (for production Lightning callbacks) should use HMAC-SHA256

---

## Licence

MIT — free to use, modify, and deploy.
Build something sovereign.
