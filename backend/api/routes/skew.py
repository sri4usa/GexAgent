"""
Implements Skew endpoints: GET /api/v1/skew/{ticker}
"""

from fastapi import APIRouter, HTTPException
from state.redis_client import redis
from schemas.data_contracts import SkewState

router = APIRouter()

@router.get("/api/v1/skew/{ticker}", response_model=SkewState)
async def get_skew_state(ticker: str):
    skew = await redis.get_skew_state(ticker)
    if not skew:
        raise HTTPException(404, "No skew state available for this instrument")
    return skew
