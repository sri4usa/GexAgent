"""
Implements Flip endpoints: GET /api/v1/flip/{ticker}
"""

from fastapi import APIRouter, HTTPException
from state.redis_client import redis
from schemas.data_contracts import FlipLevels

router = APIRouter()

@router.get("/api/v1/flip/{ticker}", response_model=FlipLevels)
async def get_flip_levels(ticker: str):
    levels = await redis.get_flip_levels(ticker)
    if not levels:
        raise HTTPException(404, "No flip levels available for this instrument")
    return levels
