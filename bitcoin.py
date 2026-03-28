"""
AetherCommerce — Bitcoin + Lightning Network Adapter
Handles on-chain BTC payments and Lightning micropayments.

Production notes
────────────────
• On-chain: integrates with Electrum/Bitcoin Core RPC or a custodial provider
  (e.g. BTCPay Server, OpenNode, Coinbase Commerce).
• Lightning: integrates with LND, CLN, or LNBits REST APIs.
• This module provides the interface and uses environment stubs for dev mode.
"""

from __future__ import annotations
import asyncio
import hashlib
import hmac
import logging
import os
import secrets
import time
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Dict, Optional, Tuple

import httpx

logger = logging.getLogger("aethercommerce.crypto.bitcoin")

# ─────────────────────────────────────────────────────────────────────────────
# Config
# ─────────────────────────────────────────────────────────────────────────────

BTC_NODE_URL  = os.getenv("BTC_NODE_URL", "http://localhost:8332")
BTC_RPC_USER  = os.getenv("BTC_RPC_USER", "rpcuser")
BTC_RPC_PASS  = os.getenv("BTC_RPC_PASS", "rpcpassword")
BTC_WALLET    = os.getenv("BTC_WALLET", "aethercommerce")
LND_URL       = os.getenv("LND_URL", "https://localhost:8080")
LND_MACAROON  = os.getenv("LND_MACAROON", "")            # hex admin.macaroon
INVOICE_TTL   = int(os.getenv("BTC_INVOICE_TTL", "3600")) # seconds
LN_INVOICE_TTL= int(os.getenv("LN_INVOICE_TTL", "600"))   # Lightning: 10 min
REQUIRED_CONFS= int(os.getenv("BTC_REQUIRED_CONFS", "1"))
DEV_MODE      = os.getenv("DEV_MODE", "true").lower() == "true"


# ─────────────────────────────────────────────────────────────────────────────
# Data classes
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class BTCInvoice:
    payment_id: str
    address: str
    amount_btc: float
    amount_usd: float
    exchange_rate: float
    payment_uri: str            # bitcoin:<addr>?amount=X&label=Y
    expires_at: datetime
    is_lightning: bool = False
    ln_invoice: Optional[str] = None    # BOLT-11 invoice


@dataclass
class BTCPaymentStatus:
    payment_id: str
    address: str
    amount_expected: float
    amount_received: float
    confirmations: int
    is_confirmed: bool
    tx_hash: Optional[str]


# ─────────────────────────────────────────────────────────────────────────────
# Bitcoin Adapter
# ─────────────────────────────────────────────────────────────────────────────

class BitcoinAdapter:
    """
    Adapter for on-chain Bitcoin payments.
    Dev mode returns deterministic stub data so the stack runs without a node.
    """

    def __init__(self):
        self._client = httpx.AsyncClient(timeout=10.0)
        self._pending: Dict[str, BTCInvoice] = {}

    async def close(self):
        await self._client.aclose()

    # ── Address generation ───────────────────────────────────────────────────

    async def get_new_address(self, label: str = "") -> str:
        if DEV_MODE:
            # Deterministic testnet-style address for dev
            seed = hashlib.sha256(f"{label}{time.time()}".encode()).hexdigest()
            return "bc1q" + seed[:38]
        try:
            resp = await self._rpc("getnewaddress", [label, "bech32"])
            return resp["result"]
        except Exception as e:
            logger.error("BTC getnewaddress failed: %s", e)
            raise

    # ── Invoice creation ─────────────────────────────────────────────────────

    async def create_invoice(
        self,
        payment_id: str,
        amount_usd: float,
        exchange_rate: float,   # USD per BTC
        order_ref: str = "",
    ) -> BTCInvoice:
        amount_btc = round(amount_usd / exchange_rate, 8)
        address = await self.get_new_address(label=f"order-{order_ref}")
        uri = f"bitcoin:{address}?amount={amount_btc}&label=AetherCommerce&message={order_ref}"
        expires_at = datetime.utcnow() + timedelta(seconds=INVOICE_TTL)

        invoice = BTCInvoice(
            payment_id=payment_id,
            address=address,
            amount_btc=amount_btc,
            amount_usd=amount_usd,
            exchange_rate=exchange_rate,
            payment_uri=uri,
            expires_at=expires_at,
        )
        self._pending[payment_id] = invoice
        logger.info(
            "🟠  BTC invoice created: %s | %.8f BTC @ $%.2f",
            address[:16], amount_btc, exchange_rate,
        )
        return invoice

    # ── Payment verification ─────────────────────────────────────────────────

    async def check_payment(self, payment_id: str) -> BTCPaymentStatus:
        invoice = self._pending.get(payment_id)
        if not invoice:
            raise ValueError(f"Unknown payment_id: {payment_id}")

        if DEV_MODE:
            # Simulate: 30% chance confirmed after first check
            confirmed = secrets.randbelow(10) > 6
            return BTCPaymentStatus(
                payment_id=payment_id,
                address=invoice.address,
                amount_expected=invoice.amount_btc,
                amount_received=invoice.amount_btc if confirmed else 0.0,
                confirmations=1 if confirmed else 0,
                is_confirmed=confirmed,
                tx_hash="aabbcc" + secrets.token_hex(16) if confirmed else None,
            )
        try:
            resp = await self._rpc(
                "getreceivedbyaddress",
                [invoice.address, REQUIRED_CONFS],
            )
            received = float(resp["result"])
            confirmed = received >= invoice.amount_btc * 0.999  # 0.1% tolerance
            return BTCPaymentStatus(
                payment_id=payment_id,
                address=invoice.address,
                amount_expected=invoice.amount_btc,
                amount_received=received,
                confirmations=REQUIRED_CONFS if confirmed else 0,
                is_confirmed=confirmed,
                tx_hash=None,   # fetch separately from listtransactions
            )
        except Exception as e:
            logger.error("BTC payment check failed: %s", e)
            raise

    # ── Internal RPC helper ──────────────────────────────────────────────────

    async def _rpc(self, method: str, params: list) -> Dict:
        payload = {
            "jsonrpc": "1.0",
            "id": "aethercommerce",
            "method": method,
            "params": params,
        }
        resp = await self._client.post(
            f"{BTC_NODE_URL}/wallet/{BTC_WALLET}",
            json=payload,
            auth=(BTC_RPC_USER, BTC_RPC_PASS),
        )
        resp.raise_for_status()
        return resp.json()


# ─────────────────────────────────────────────────────────────────────────────
# Lightning Network Adapter
# ─────────────────────────────────────────────────────────────────────────────

class LightningAdapter:
    """
    Adapter for Lightning Network micropayments via LND REST API.
    Ideal for digital goods; near-instant settlement.
    """

    def __init__(self):
        self._client = httpx.AsyncClient(
            timeout=10.0,
            verify=False,       # LND often uses self-signed certs
            headers={"Grpc-Metadata-macaroon": LND_MACAROON},
        )
        self._pending: Dict[str, dict] = {}

    async def close(self):
        await self._client.aclose()

    async def create_invoice(
        self,
        payment_id: str,
        amount_sat: int,
        memo: str = "AetherCommerce",
    ) -> BTCInvoice:
        """
        Create a BOLT-11 Lightning invoice.
        amount_sat: amount in satoshis
        """
        if DEV_MODE:
            fake_invoice = (
                "lnbc" + str(amount_sat) +
                "u1p" + secrets.token_hex(32) +
                "xyzaethercommerce"
            )
            amount_btc = amount_sat / 100_000_000
            invoice = BTCInvoice(
                payment_id=payment_id,
                address="",
                amount_btc=amount_btc,
                amount_usd=0.0,     # set by caller
                exchange_rate=0.0,
                payment_uri=f"lightning:{fake_invoice}",
                expires_at=datetime.utcnow() + timedelta(seconds=LN_INVOICE_TTL),
                is_lightning=True,
                ln_invoice=fake_invoice,
            )
            self._pending[payment_id] = {"invoice": fake_invoice, "paid": False}
            logger.info("⚡  LN invoice created: %d sat | memo=%s", amount_sat, memo)
            return invoice

        resp = await self._client.post(
            f"{LND_URL}/v1/invoices",
            json={
                "memo": memo,
                "value": str(amount_sat),
                "expiry": str(LN_INVOICE_TTL),
            },
        )
        resp.raise_for_status()
        data = resp.json()
        bolt11 = data["payment_request"]
        r_hash = data["r_hash"]
        self._pending[payment_id] = {"r_hash": r_hash, "bolt11": bolt11, "paid": False}

        return BTCInvoice(
            payment_id=payment_id,
            address="",
            amount_btc=amount_sat / 100_000_000,
            amount_usd=0.0,
            exchange_rate=0.0,
            payment_uri=f"lightning:{bolt11}",
            expires_at=datetime.utcnow() + timedelta(seconds=LN_INVOICE_TTL),
            is_lightning=True,
            ln_invoice=bolt11,
        )

    async def check_payment(self, payment_id: str) -> BTCPaymentStatus:
        info = self._pending.get(payment_id)
        if not info:
            raise ValueError(f"Unknown LN payment_id: {payment_id}")

        if DEV_MODE:
            paid = secrets.randbelow(10) > 5
            return BTCPaymentStatus(
                payment_id=payment_id,
                address="",
                amount_expected=0,
                amount_received=0,
                confirmations=1 if paid else 0,
                is_confirmed=paid,
                tx_hash=secrets.token_hex(32) if paid else None,
            )

        r_hash = info["r_hash"]
        resp = await self._client.get(f"{LND_URL}/v1/invoice/{r_hash}")
        resp.raise_for_status()
        data = resp.json()
        paid = data.get("state") == "SETTLED"
        return BTCPaymentStatus(
            payment_id=payment_id,
            address="",
            amount_expected=int(data.get("value", 0)),
            amount_received=int(data.get("amt_paid_sat", 0)),
            confirmations=1 if paid else 0,
            is_confirmed=paid,
            tx_hash=data.get("r_preimage") if paid else None,
        )

    # ── Utility ──────────────────────────────────────────────────────────────

    @staticmethod
    def usd_to_sat(usd: float, btc_price: float) -> int:
        """Convert USD amount to satoshis."""
        btc = usd / btc_price
        return int(btc * 100_000_000)


# ─────────────────────────────────────────────────────────────────────────────
# Singleton instances
# ─────────────────────────────────────────────────────────────────────────────
bitcoin_adapter   = BitcoinAdapter()
lightning_adapter = LightningAdapter()
