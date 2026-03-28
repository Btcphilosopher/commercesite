"""
AetherCommerce - Main FastAPI Application
Anglo-futurist multi-crypto e-commerce platform with PoW hosting
"""

from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Depends, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.staticfiles import StaticFiles
import asyncio
import logging
import uvicorn

from database import engine, Base, get_db
from routers import products, orders, payments, auth, admin, pow_router
from pow.token_system import PoWTokenSystem
from crypto.price_feed import CryptoPriceFeed

# ─────────────────────────────────────────────
# Logging
# ─────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s │ %(name)s │ %(levelname)s │ %(message)s",
)
logger = logging.getLogger("aethercommerce")

# ─────────────────────────────────────────────
# App-wide singletons
# ─────────────────────────────────────────────
pow_system = PoWTokenSystem()
price_feed = CryptoPriceFeed()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup/shutdown lifecycle."""
    logger.info("⚡  AetherCommerce initialising…")
    Base.metadata.create_all(bind=engine)
    await pow_system.start()
    await price_feed.start()
    logger.info("✅  All systems online.")
    yield
    logger.info("🔻  Shutting down AetherCommerce…")
    await pow_system.stop()
    await price_feed.stop()


# ─────────────────────────────────────────────
# FastAPI instance
# ─────────────────────────────────────────────
app = FastAPI(
    title="AetherCommerce API",
    description=(
        "Anglo-futurist multi-crypto e-commerce platform. "
        "Supports Bitcoin (on-chain + Lightning), Tether (USDT), "
        "Monero (XMR), Stellar (XLM) with optional PoW hosting."
    ),
    version="1.0.0",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    lifespan=lifespan,
)

# ─────────────────────────────────────────────
# Middleware
# ─────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "https://aethercommerce.io"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(GZipMiddleware, minimum_size=1000)

# ─────────────────────────────────────────────
# Routers
# ─────────────────────────────────────────────
app.include_router(auth.router,       prefix="/api/auth",     tags=["Auth"])
app.include_router(products.router,   prefix="/api/products", tags=["Products"])
app.include_router(orders.router,     prefix="/api/orders",   tags=["Orders"])
app.include_router(payments.router,   prefix="/api/payments", tags=["Payments"])
app.include_router(admin.router,      prefix="/api/admin",    tags=["Admin"])
app.include_router(pow_router.router, prefix="/api/pow",      tags=["PoW"])


# ─────────────────────────────────────────────
# Health / meta endpoints
# ─────────────────────────────────────────────
@app.get("/api/health")
async def health_check():
    return {
        "status": "online",
        "pow_active": pow_system.is_active,
        "price_feed": price_feed.is_alive,
        "version": "1.0.0",
    }


@app.get("/api/network/stats")
async def network_stats():
    """Live PoW + price stats for the frontend dashboard."""
    return {
        "pow": await pow_system.get_stats(),
        "prices": price_feed.latest_prices,
    }


# ─────────────────────────────────────────────
# Entry-point
# ─────────────────────────────────────────────
if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info",
    )
