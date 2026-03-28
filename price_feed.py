"""
AetherCommerce — Crypto Price Feed
Polls CoinGecko (free tier) every 60 s for BTC, XMR, XLM prices.
USDT is pegged at $1.00.
"""

from __future__ import annotations
import asyncio
import logging
import os
import time
from datetime import datetime
from typing import Dict

import httpx

logger = logging.getLogger("aethercommerce.price_feed")

POLL_INTERVAL = int(os.getenv("PRICE_POLL_INTERVAL", "60"))  # seconds
COINGECKO_URL = "https://api.coingecko.com/api/v3/simple/price"

COIN_IDS = {
    "BTC":    "bitcoin",
    "XMR":    "monero",
    "XLM":    "stellar",
}

# Fallback prices in case the feed is unreachable
FALLBACK_PRICES: Dict[str, float] = {
    "BTC":        65000.0,
    "BTC_LN":     65000.0,
    "USDT_ERC20": 1.0,
    "USDT_TRC20": 1.0,
    "XMR":        165.0,
    "XLM":        0.11,
    "AETHER":     0.01,
}


class CryptoPriceFeed:
    """
    Background price feed.  Call .start() on app startup; .stop() on shutdown.
    Read prices from .latest_prices dict.
    """

    def __init__(self):
        self.latest_prices: Dict[str, float] = dict(FALLBACK_PRICES)
        self.is_alive: bool = False
        self._task: asyncio.Task | None = None
        self._client = httpx.AsyncClient(timeout=10.0)

    async def start(self):
        self.is_alive = True
        self._task = asyncio.create_task(self._poll_loop())
        logger.info("📈  Price feed started.")

    async def stop(self):
        self.is_alive = False
        if self._task:
            self._task.cancel()
        await self._client.aclose()
        logger.info("📉  Price feed stopped.")

    async def _poll_loop(self):
        while self.is_alive:
            try:
                await self._fetch_prices()
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.warning("Price feed error (using fallback): %s", e)
            await asyncio.sleep(POLL_INTERVAL)

    async def _fetch_prices(self):
        ids = ",".join(COIN_IDS.values())
        resp = await self._client.get(
            COINGECKO_URL,
            params={"ids": ids, "vs_currencies": "usd"},
        )
        resp.raise_for_status()
        data = resp.json()

        btc_price = data.get("bitcoin", {}).get("usd", self.latest_prices["BTC"])
        xmr_price = data.get("monero",  {}).get("usd", self.latest_prices["XMR"])
        xlm_price = data.get("stellar", {}).get("usd", self.latest_prices["XLM"])

        self.latest_prices.update({
            "BTC":        btc_price,
            "BTC_LN":     btc_price,   # same rate, different channel
            "USDT_ERC20": 1.0,
            "USDT_TRC20": 1.0,
            "XMR":        xmr_price,
            "XLM":        xlm_price,
            "AETHER":     0.01,        # native PoW token — fixed for now
        })
        logger.debug(
            "Prices updated: BTC=$%.0f XMR=$%.2f XLM=$%.4f",
            btc_price, xmr_price, xlm_price,
        )

    def convert(self, amount_usd: float, currency: str) -> float:
        """Convert USD to crypto amount."""
        rate = self.latest_prices.get(currency)
        if not rate:
            raise ValueError(f"Unknown currency: {currency}")
        return round(amount_usd / rate, 8)
