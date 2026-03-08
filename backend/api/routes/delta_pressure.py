"""
Implements Delta Pressure endpoints: GET /api/v1/delta-pressure/{ticker}
"""

from fastapi import APIRouter, HTTPException
from backend.state.redis_client import redis
from schemas.data_contracts import DeltaPressureState

router = APIRouter(prefix="/api/v1")

@router.get("/delta-pressure/{ticker}", response_model=DeltaPressureState)
async def get_delta_pressure_state(ticker: str):
    state = await redis.get_delta_pressure_state(ticker)
    if not state:
        raise HTTPException(404, "No delta pressure state available for this instrument")
    return state
