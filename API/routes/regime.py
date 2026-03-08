"""
Implements Regime endpoints: GET /api/v1/regime/{ticker}
"""

from fastapi import APIRouter, HTTPException
from state.redis_client import redis
from schemas.data_contracts import RegimeState

router = APIRouter()

@router.get("/api/v1/regime/{ticker}", response_model=RegimeState)
async def get_regime_state(ticker: str):
    regime = await redis.get_regime_state(ticker)
    if not regime:
        raise HTTPException(404, "No regime state available for this instrument")
    return regime
