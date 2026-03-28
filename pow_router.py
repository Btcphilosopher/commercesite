"""AetherCommerce — PoW Router"""
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database import get_db
from schemas import PoWSessionStart, PoWSessionRead, PoWShareSubmit, PoWNetworkStats
from pow.token_system import PoWTokenSystem
from routers.auth import get_current_user
from models import User

router = APIRouter()
pow_system = PoWTokenSystem()


@router.get("/stats", response_model=PoWNetworkStats)
async def get_network_stats():
    stats = await pow_system.get_stats()
    return PoWNetworkStats(
        total_sessions=stats["total_sessions"],
        active_sessions=stats["active_sessions"],
        network_hash_rate=stats["network_hash_rate_mhs"],
        total_tokens_issued=stats["total_tokens_issued"],
        current_difficulty=stats["current_difficulty"],
        last_block_time=None,
        hosting_uptime_pct=stats["hosting_uptime_pct"],
    )


@router.post("/session/start")
async def start_session(
    payload: PoWSessionStart,
    db: Session = Depends(get_db),
):
    """Start an anonymous or authenticated mining session."""
    user_id = payload.user_id
    session = await pow_system.create_session(user_id=user_id)
    return {
        "session_key": session.session_key,
        "difficulty": pow_system._difficulty,
        "chain_height": pow_system.chain_height,
        "last_block_hash": pow_system.last_block.block_hash,
        "current_reward": pow_system.current_reward,
    }


@router.post("/session/submit")
async def submit_share(payload: PoWShareSubmit):
    """Submit a PoW share/block candidate."""
    result = await pow_system.submit_share(
        session_key=payload.session_key,
        nonce=payload.nonce,
        hash_result=payload.hash_result,
        miner_addr=payload.session_key,
    )
    return result


@router.post("/session/heartbeat")
async def heartbeat(session_key: str, hash_rate: float = 0.0, hashes: float = 0.0):
    """Update session heartbeat and hash rate."""
    await pow_system.update_session(session_key, hash_rate, hashes)
    stats = pow_system.get_session_stats(session_key)
    return stats or {"error": "session not found"}


@router.get("/session/{session_key}")
def get_session(session_key: str):
    stats = pow_system.get_session_stats(session_key)
    if not stats:
        raise HTTPException(404, "Session not found")
    return stats


@router.get("/chain/tip")
def chain_tip():
    block = pow_system.last_block
    return {
        "height": pow_system.chain_height,
        "hash": block.block_hash,
        "timestamp": block.timestamp,
        "difficulty": pow_system._difficulty,
        "reward": pow_system.current_reward,
    }
