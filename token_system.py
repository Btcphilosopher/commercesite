"""
AetherCommerce — Proof-of-Work Token System
Lightweight SHA-256 PoW chain for AETHER token issuance.

Architecture
────────────
• Each block requires miners to find a nonce such that:
      SHA256(prev_hash + miner_addr + nonce + timestamp) starts with <difficulty> zeros
• Difficulty auto-adjusts every RETARGET_INTERVAL blocks to maintain TARGET_BLOCK_TIME.
• Tokens issued per block halve every HALVING_INTERVAL blocks (Bitcoin-style).
• Sessions track individual contribution; tokens can be used as payment at checkout.
• Falls back to standard server hosting if no miners are active.
"""

from __future__ import annotations
import asyncio
import hashlib
import json
import logging
import os
import secrets
import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional

logger = logging.getLogger("aethercommerce.pow")

# ─────────────────────────────────────────────────────────────────────────────
# Constants
# ─────────────────────────────────────────────────────────────────────────────

INITIAL_DIFFICULTY   = int(os.getenv("POW_INITIAL_DIFFICULTY", "4"))       # leading zeros
TARGET_BLOCK_TIME    = int(os.getenv("POW_TARGET_BLOCK_TIME", "60"))       # seconds
RETARGET_INTERVAL    = int(os.getenv("POW_RETARGET_INTERVAL", "10"))       # blocks
INITIAL_REWARD       = float(os.getenv("POW_INITIAL_REWARD", "50.0"))      # AETHER per block
HALVING_INTERVAL     = int(os.getenv("POW_HALVING_INTERVAL", "210"))       # blocks
MAX_SUPPLY           = float(os.getenv("POW_MAX_SUPPLY", "21_000_000"))    # AETHER
SESSION_TIMEOUT      = int(os.getenv("POW_SESSION_TIMEOUT", "120"))        # seconds
HOSTING_MIN_SESSIONS = int(os.getenv("POW_MIN_SESSIONS", "3"))            # fallback threshold


# ─────────────────────────────────────────────────────────────────────────────
# Data Classes
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class Block:
    index: int
    prev_hash: str
    miner_addr: str
    nonce: str
    timestamp: float
    difficulty: int
    tokens_issued: float
    block_hash: str = field(init=False)

    def __post_init__(self):
        self.block_hash = self._compute_hash()

    def _compute_hash(self) -> str:
        payload = json.dumps({
            "index": self.index,
            "prev_hash": self.prev_hash,
            "miner_addr": self.miner_addr,
            "nonce": self.nonce,
            "timestamp": self.timestamp,
        }, sort_keys=True)
        return hashlib.sha256(payload.encode()).hexdigest()

    def is_valid(self) -> bool:
        return (
            self.block_hash == self._compute_hash()
            and self.block_hash.startswith("0" * self.difficulty)
        )


@dataclass
class MinerSession:
    session_key: str
    user_id: Optional[str]
    started_at: float
    last_seen: float
    hash_rate: float        # MH/s
    total_hashes: float
    tokens_earned: float
    is_active: bool = True


# ─────────────────────────────────────────────────────────────────────────────
# PoW Token System
# ─────────────────────────────────────────────────────────────────────────────

class PoWTokenSystem:
    """
    In-memory PoW token system.
    For production: persist blocks + sessions to the DB via SQLAlchemy models.
    """

    def __init__(self):
        self._chain: List[Block] = []
        self._sessions: Dict[str, MinerSession] = {}
        self._difficulty: int = INITIAL_DIFFICULTY
        self._total_issued: float = 0.0
        self._running: bool = False
        self._lock = asyncio.Lock()
        self._genesis()

    # ── Lifecycle ────────────────────────────────────────────────────────────

    def _genesis(self):
        genesis = Block(
            index=0,
            prev_hash="0" * 64,
            miner_addr="genesis",
            nonce="0",
            timestamp=time.time(),
            difficulty=1,
            tokens_issued=0.0,
        )
        self._chain.append(genesis)
        logger.info("⛏  Genesis block created: %s", genesis.block_hash[:16])

    async def start(self):
        self._running = True
        asyncio.create_task(self._difficulty_retarget_loop())
        asyncio.create_task(self._session_cleanup_loop())
        logger.info("⚡  PoW system started (difficulty=%d)", self._difficulty)

    async def stop(self):
        self._running = False
        logger.info("🔻  PoW system stopped.")

    # ── Properties ──────────────────────────────────────────────────────────

    @property
    def is_active(self) -> bool:
        return self._running

    @property
    def chain_height(self) -> int:
        return len(self._chain) - 1

    @property
    def last_block(self) -> Block:
        return self._chain[-1]

    @property
    def current_reward(self) -> float:
        halvings = self.chain_height // HALVING_INTERVAL
        reward = INITIAL_REWARD / (2 ** halvings)
        return max(reward, 0.0) if self._total_issued < MAX_SUPPLY else 0.0

    @property
    def active_sessions(self) -> List[MinerSession]:
        cutoff = time.time() - SESSION_TIMEOUT
        return [s for s in self._sessions.values() if s.last_seen > cutoff]

    @property
    def network_hash_rate(self) -> float:
        """Aggregate MH/s from all active sessions."""
        return sum(s.hash_rate for s in self.active_sessions)

    @property
    def hosting_mode(self) -> str:
        """Return 'pow' if enough miners are active, else 'standard'."""
        return "pow" if len(self.active_sessions) >= HOSTING_MIN_SESSIONS else "standard"

    # ── Session Management ───────────────────────────────────────────────────

    async def create_session(self, user_id: Optional[str] = None) -> MinerSession:
        async with self._lock:
            key = secrets.token_hex(16)
            session = MinerSession(
                session_key=key,
                user_id=user_id,
                started_at=time.time(),
                last_seen=time.time(),
                hash_rate=0.0,
                total_hashes=0.0,
                tokens_earned=0.0,
            )
            self._sessions[key] = session
            logger.info("🟢  New miner session: %s (user=%s)", key[:8], user_id)
            return session

    async def update_session(self, session_key: str, hash_rate: float, hashes: float):
        async with self._lock:
            if session_key in self._sessions:
                s = self._sessions[session_key]
                s.hash_rate = hash_rate
                s.total_hashes += hashes
                s.last_seen = time.time()

    # ── Share / Block Submission ─────────────────────────────────────────────

    async def submit_share(
        self,
        session_key: str,
        nonce: str,
        hash_result: str,
        miner_addr: str = "anonymous",
    ) -> Dict:
        """
        Validate a submitted PoW share.
        Returns whether it was accepted and whether it completed a full block.
        """
        async with self._lock:
            # Check share validity (simplified difficulty)
            share_difficulty = len(hash_result) - len(hash_result.lstrip("0"))
            accepted = share_difficulty >= max(1, self._difficulty - 2)

            block_found = hash_result.startswith("0" * self._difficulty)

            if accepted and session_key in self._sessions:
                session = self._sessions[session_key]
                session.last_seen = time.time()

                if block_found:
                    reward = self.current_reward
                    new_block = Block(
                        index=len(self._chain),
                        prev_hash=self.last_block.block_hash,
                        miner_addr=miner_addr,
                        nonce=nonce,
                        timestamp=time.time(),
                        difficulty=self._difficulty,
                        tokens_issued=reward,
                    )
                    self._chain.append(new_block)
                    self._total_issued += reward
                    session.tokens_earned += reward

                    logger.info(
                        "🏆  Block #%d found by %s | hash=%s | reward=%.2f AETHER",
                        new_block.index, session_key[:8], new_block.block_hash[:16], reward,
                    )
                    return {
                        "accepted": True,
                        "block_found": True,
                        "block_index": new_block.index,
                        "block_hash": new_block.block_hash,
                        "reward": reward,
                    }

            return {"accepted": accepted, "block_found": False}

    # ── Stats ────────────────────────────────────────────────────────────────

    async def get_stats(self) -> Dict:
        active = self.active_sessions
        last_block_dt = datetime.utcfromtimestamp(
            self.last_block.timestamp
        ).isoformat() if self._chain else None

        return {
            "chain_height": self.chain_height,
            "total_sessions": len(self._sessions),
            "active_sessions": len(active),
            "network_hash_rate_mhs": round(self.network_hash_rate, 3),
            "total_tokens_issued": round(self._total_issued, 4),
            "max_supply": MAX_SUPPLY,
            "current_difficulty": self._difficulty,
            "current_reward": self.current_reward,
            "last_block_time": last_block_dt,
            "hosting_mode": self.hosting_mode,
            "hosting_uptime_pct": self._compute_uptime(),
        }

    def get_session_stats(self, session_key: str) -> Optional[Dict]:
        s = self._sessions.get(session_key)
        if not s:
            return None
        return {
            "session_key": session_key,
            "hash_rate": s.hash_rate,
            "total_hashes": s.total_hashes,
            "tokens_earned": s.tokens_earned,
            "duration_s": time.time() - s.started_at,
            "is_active": s.last_seen > time.time() - SESSION_TIMEOUT,
        }

    def _compute_uptime(self) -> float:
        """Simple uptime heuristic: ratio of active to max expected sessions."""
        ratio = len(self.active_sessions) / max(HOSTING_MIN_SESSIONS, 1)
        return min(round(ratio * 100, 1), 100.0)

    # ── Background Loops ─────────────────────────────────────────────────────

    async def _difficulty_retarget_loop(self):
        """Auto-adjust difficulty to maintain TARGET_BLOCK_TIME."""
        while self._running:
            await asyncio.sleep(TARGET_BLOCK_TIME * RETARGET_INTERVAL)
            if len(self._chain) < RETARGET_INTERVAL + 1:
                continue
            recent = self._chain[-RETARGET_INTERVAL:]
            elapsed = recent[-1].timestamp - recent[0].timestamp
            expected = TARGET_BLOCK_TIME * RETARGET_INTERVAL
            ratio = elapsed / max(expected, 1)
            if ratio < 0.5:
                self._difficulty = min(self._difficulty + 1, 8)
            elif ratio > 2.0:
                self._difficulty = max(self._difficulty - 1, 1)
            logger.info(
                "🎯  Difficulty retarget → %d (ratio=%.2f)", self._difficulty, ratio
            )

    async def _session_cleanup_loop(self):
        """Mark stale sessions as inactive."""
        while self._running:
            await asyncio.sleep(30)
            cutoff = time.time() - SESSION_TIMEOUT
            async with self._lock:
                for s in self._sessions.values():
                    if s.last_seen < cutoff and s.is_active:
                        s.is_active = False
                        logger.debug("💤  Session %s timed out.", s.session_key[:8])

    # ── Mining Helper (server-side demo) ────────────────────────────────────

    @staticmethod
    def mine_block_demo(prev_hash: str, miner_addr: str, difficulty: int) -> Block:
        """
        CPU mine a single block (demo / testing).
        In production miners run client-side JS or native workers.
        """
        nonce = 0
        timestamp = time.time()
        target = "0" * difficulty
        while True:
            payload = json.dumps({
                "index": 0,
                "prev_hash": prev_hash,
                "miner_addr": miner_addr,
                "nonce": str(nonce),
                "timestamp": timestamp,
            }, sort_keys=True)
            h = hashlib.sha256(payload.encode()).hexdigest()
            if h.startswith(target):
                return Block(
                    index=0, prev_hash=prev_hash,
                    miner_addr=miner_addr, nonce=str(nonce),
                    timestamp=timestamp, difficulty=difficulty,
                    tokens_issued=INITIAL_REWARD,
                )
            nonce += 1
