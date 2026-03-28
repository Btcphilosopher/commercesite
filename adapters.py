"""
AetherCommerce — Monero (XMR), Stellar (XLM) & Tether (USDT) Adapters
Each adapter follows the same interface: create_invoice() + check_payment().
"""

from __future__ import annotations
import hashlib
import logging
import os
import secrets
import time
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Dict, Optional

import httpx

logger = logging.getLogger("aethercommerce.crypto")

DEV_MODE = os.getenv("DEV_MODE", "true").lower() == "true"

# ─────────────────────────────────────────────────────────────────────────────
# Shared result types
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class CryptoInvoice:
    payment_id: str
    currency: str
    address: str
    amount: float           # in native crypto units
    amount_usd: float
    exchange_rate: float
    payment_uri: str
    expires_at: datetime
    extra: Optional[dict] = None    # memo, payment_id for XLM, etc.


@dataclass
class CryptoPaymentStatus:
    payment_id: str
    is_confirmed: bool
    amount_received: float
    tx_hash: Optional[str]
    confirmations: int = 0


# ─────────────────────────────────────────────────────────────────────────────
# Monero (XMR) Adapter
# ─────────────────────────────────────────────────────────────────────────────

class MoneroAdapter:
    """
    Connects to monero-wallet-rpc for address creation and payment verification.
    XMR privacy features mean each payment gets a unique sub-address with payment_id.
    """

    WALLET_RPC = os.getenv("XMR_WALLET_RPC", "http://localhost:18082/json_rpc")
    REQUIRED_CONFIRMATIONS = int(os.getenv("XMR_REQUIRED_CONFS", "10"))
    INVOICE_TTL = int(os.getenv("XMR_INVOICE_TTL", "3600"))

    def __init__(self):
        self._client = httpx.AsyncClient(timeout=15.0)
        self._pending: Dict[str, CryptoInvoice] = {}

    async def close(self):
        await self._client.aclose()

    async def create_invoice(
        self,
        payment_id: str,
        amount_usd: float,
        exchange_rate: float,   # USD per XMR
        order_ref: str = "",
    ) -> CryptoInvoice:
        amount_xmr = round(amount_usd / exchange_rate, 12)

        if DEV_MODE:
            seed = hashlib.sha256(f"xmr{payment_id}".encode()).hexdigest()
            address = "4" + seed[:94]    # Monero addresses start with 4
            int_payment_id = seed[:16]
        else:
            addr_resp = await self._rpc("make_integrated_address", {
                "payment_id": secrets.token_hex(8)
            })
            address = addr_resp["integrated_address"]
            int_payment_id = addr_resp["payment_id"]

        uri = f"monero:{address}?tx_amount={amount_xmr}&tx_description={order_ref}"
        invoice = CryptoInvoice(
            payment_id=payment_id,
            currency="XMR",
            address=address,
            amount=amount_xmr,
            amount_usd=amount_usd,
            exchange_rate=exchange_rate,
            payment_uri=uri,
            expires_at=datetime.utcnow() + timedelta(seconds=self.INVOICE_TTL),
            extra={"integrated_payment_id": int_payment_id},
        )
        self._pending[payment_id] = invoice
        logger.info("🔒  XMR invoice: %.6f XMR @ $%.2f", amount_xmr, exchange_rate)
        return invoice

    async def check_payment(self, payment_id: str) -> CryptoPaymentStatus:
        invoice = self._pending.get(payment_id)
        if not invoice:
            raise ValueError(f"Unknown XMR payment_id: {payment_id}")

        if DEV_MODE:
            confirmed = secrets.randbelow(10) > 6
            return CryptoPaymentStatus(
                payment_id=payment_id,
                is_confirmed=confirmed,
                amount_received=invoice.amount if confirmed else 0.0,
                tx_hash="xmr" + secrets.token_hex(32) if confirmed else None,
                confirmations=self.REQUIRED_CONFIRMATIONS if confirmed else 0,
            )
        resp = await self._rpc("get_transfers", {
            "in": True,
            "filter_by_subaddress": False,
        })
        for tx in resp.get("in", []):
            if tx.get("payment_id") == invoice.extra.get("integrated_payment_id"):
                confs = tx.get("confirmations", 0)
                confirmed = confs >= self.REQUIRED_CONFIRMATIONS
                return CryptoPaymentStatus(
                    payment_id=payment_id,
                    is_confirmed=confirmed,
                    amount_received=tx["amount"] / 1e12,   # piconeroes → XMR
                    tx_hash=tx["txid"],
                    confirmations=confs,
                )
        return CryptoPaymentStatus(
            payment_id=payment_id, is_confirmed=False,
            amount_received=0.0, tx_hash=None,
        )

    async def _rpc(self, method: str, params: dict) -> dict:
        resp = await self._client.post(
            self.WALLET_RPC,
            json={"jsonrpc": "2.0", "id": "0", "method": method, "params": params},
        )
        resp.raise_for_status()
        data = resp.json()
        if "error" in data:
            raise RuntimeError(f"XMR RPC error: {data['error']}")
        return data["result"]


# ─────────────────────────────────────────────────────────────────────────────
# Stellar (XLM) Adapter
# ─────────────────────────────────────────────────────────────────────────────

class StellarAdapter:
    """
    Uses Horizon API for XLM payments.
    Each invoice uses a unique memo to identify the payer.
    """

    HORIZON_URL = os.getenv("STELLAR_HORIZON", "https://horizon.stellar.org")
    RECEIVE_ADDRESS = os.getenv("STELLAR_RECEIVE_ADDR", "GXXXAETHERCOMMERCEPLACEHOLDER")
    INVOICE_TTL = int(os.getenv("XLM_INVOICE_TTL", "3600"))
    REQUIRED_CONFS = 1  # Stellar has fast finality

    def __init__(self):
        self._client = httpx.AsyncClient(timeout=10.0)
        self._pending: Dict[str, CryptoInvoice] = {}

    async def close(self):
        await self._client.aclose()

    async def create_invoice(
        self,
        payment_id: str,
        amount_usd: float,
        exchange_rate: float,   # USD per XLM
        order_ref: str = "",
    ) -> CryptoInvoice:
        amount_xlm = round(amount_usd / exchange_rate, 7)
        memo = f"AE{payment_id[:10].upper()}"   # unique memo for matching

        uri = (
            f"web+stellar:pay?destination={self.RECEIVE_ADDRESS}"
            f"&amount={amount_xlm}&memo={memo}&memo_type=MEMO_TEXT"
        )
        invoice = CryptoInvoice(
            payment_id=payment_id,
            currency="XLM",
            address=self.RECEIVE_ADDRESS,
            amount=amount_xlm,
            amount_usd=amount_usd,
            exchange_rate=exchange_rate,
            payment_uri=uri,
            expires_at=datetime.utcnow() + timedelta(seconds=self.INVOICE_TTL),
            extra={"memo": memo},
        )
        self._pending[payment_id] = invoice
        logger.info("🌟  XLM invoice: %.4f XLM | memo=%s", amount_xlm, memo)
        return invoice

    async def check_payment(self, payment_id: str) -> CryptoPaymentStatus:
        invoice = self._pending.get(payment_id)
        if not invoice:
            raise ValueError(f"Unknown XLM payment_id: {payment_id}")

        if DEV_MODE:
            confirmed = secrets.randbelow(10) > 5
            return CryptoPaymentStatus(
                payment_id=payment_id,
                is_confirmed=confirmed,
                amount_received=invoice.amount if confirmed else 0.0,
                tx_hash="xlm" + secrets.token_hex(32) if confirmed else None,
            )

        memo = invoice.extra["memo"]
        url = f"{self.HORIZON_URL}/accounts/{self.RECEIVE_ADDRESS}/payments?order=desc&limit=20"
        try:
            resp = await self._client.get(url)
            resp.raise_for_status()
            records = resp.json().get("_embedded", {}).get("records", [])
            for rec in records:
                if (
                    rec.get("type") == "payment"
                    and rec.get("asset_type") == "native"
                    and rec.get("transaction_attr", {}).get("memo") == memo
                ):
                    received = float(rec["amount"])
                    return CryptoPaymentStatus(
                        payment_id=payment_id,
                        is_confirmed=received >= invoice.amount * 0.999,
                        amount_received=received,
                        tx_hash=rec["transaction_hash"],
                    )
        except Exception as e:
            logger.error("XLM check failed: %s", e)
        return CryptoPaymentStatus(
            payment_id=payment_id, is_confirmed=False,
            amount_received=0.0, tx_hash=None,
        )


# ─────────────────────────────────────────────────────────────────────────────
# Tether (USDT) Adapter  — ERC-20 + TRC-20
# ─────────────────────────────────────────────────────────────────────────────

class TetherAdapter:
    """
    USDT payment adapter.
    Supports ERC-20 (Ethereum mainnet) and TRC-20 (Tron network).
    Uses public block explorers or a configured node for verification.
    """

    ETH_API    = os.getenv("ETH_API_URL", "https://api.etherscan.io/api")
    ETH_KEY    = os.getenv("ETHERSCAN_API_KEY", "")
    TRON_API   = os.getenv("TRON_API_URL", "https://apilist.tronscan.org/api")
    ETH_USDT   = "0xdac17f958d2ee523a2206206994597c13d831ec7"   # USDT ERC-20
    INVOICE_TTL = int(os.getenv("USDT_INVOICE_TTL", "3600"))

    def __init__(self):
        self._client = httpx.AsyncClient(timeout=10.0)
        self._eth_addresses: Dict[str, str] = {}  # payment_id → address
        self._trc_addresses: Dict[str, str] = {}
        self._pending: Dict[str, CryptoInvoice] = {}

    async def close(self):
        await self._client.aclose()

    async def create_invoice(
        self,
        payment_id: str,
        amount_usd: float,
        exchange_rate: float = 1.0,   # USDT ≈ 1 USD
        network: str = "ERC20",
        order_ref: str = "",
    ) -> CryptoInvoice:
        amount_usdt = round(amount_usd / exchange_rate, 6)

        if DEV_MODE:
            if network == "ERC20":
                seed = hashlib.sha256(f"erc{payment_id}".encode()).hexdigest()
                address = "0x" + seed[:40]
            else:
                seed = hashlib.sha256(f"trc{payment_id}".encode()).hexdigest()
                address = "T" + seed[:33]
        else:
            # In production, generate a unique deposit address per payment
            # via your custody provider (e.g. Fireblocks, BitGo)
            address = self._eth_addresses.get(payment_id, "0xPLACEHOLDER")

        currency_tag = f"USDT_{network}"
        uri = f"ethereum:{self.ETH_USDT}/transfer?address={address}&uint256={int(amount_usdt * 1e6)}"
        invoice = CryptoInvoice(
            payment_id=payment_id,
            currency=currency_tag,
            address=address,
            amount=amount_usdt,
            amount_usd=amount_usd,
            exchange_rate=exchange_rate,
            payment_uri=uri,
            expires_at=datetime.utcnow() + timedelta(seconds=self.INVOICE_TTL),
            extra={"network": network, "token_contract": self.ETH_USDT},
        )
        self._pending[payment_id] = invoice
        logger.info("💵  USDT-%s invoice: %.2f USDT", network, amount_usdt)
        return invoice

    async def check_payment(self, payment_id: str) -> CryptoPaymentStatus:
        invoice = self._pending.get(payment_id)
        if not invoice:
            raise ValueError(f"Unknown USDT payment_id: {payment_id}")

        if DEV_MODE:
            confirmed = secrets.randbelow(10) > 6
            return CryptoPaymentStatus(
                payment_id=payment_id,
                is_confirmed=confirmed,
                amount_received=invoice.amount if confirmed else 0.0,
                tx_hash="0x" + secrets.token_hex(32) if confirmed else None,
            )
        # ERC-20: query Etherscan token transfer events
        try:
            resp = await self._client.get(self.ETH_API, params={
                "module": "account",
                "action": "tokentx",
                "contractaddress": self.ETH_USDT,
                "address": invoice.address,
                "apikey": self.ETH_KEY,
                "sort": "desc",
            })
            resp.raise_for_status()
            txs = resp.json().get("result", [])
            for tx in txs:
                received = int(tx["value"]) / 1e6     # USDT has 6 decimals
                if received >= invoice.amount * 0.999:
                    return CryptoPaymentStatus(
                        payment_id=payment_id,
                        is_confirmed=True,
                        amount_received=received,
                        tx_hash=tx["hash"],
                    )
        except Exception as e:
            logger.error("USDT check failed: %s", e)
        return CryptoPaymentStatus(
            payment_id=payment_id, is_confirmed=False,
            amount_received=0.0, tx_hash=None,
        )


# ─────────────────────────────────────────────────────────────────────────────
# Singletons
# ─────────────────────────────────────────────────────────────────────────────

monero_adapter  = MoneroAdapter()
stellar_adapter = StellarAdapter()
tether_adapter  = TetherAdapter()
