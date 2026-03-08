"""
Implements GEX endpoints: GET /api/v1/gex/{ticker}, GET /api/v1/gex/{ticker}/expiry/{exp}
"""

from fastapi import APIRouter, HTTPException
from state.redis_client import redis
from schemas.data_contracts import GEXState, GEXBarChart

router = APIRouter()

@router.get("/api/v1/gex/{ticker}", response_model=GEXState)
async def get_gex_state(ticker: str):
    state = await redis.get_gex_state(ticker)
    if not state:
        raise HTTPException(404, "No GEX state available for this instrument")
    return state

@router.get("/api/v1/gex/{ticker}/expiry/{expiry}", response_model=GEXBarChart)
async def get_gex_barchart(ticker: str, expiry: str):
    barchart = await redis.get_gex_barchart(ticker, expiry)
    if not barchart:
        raise HTTPException(404, "No GEX bar chart for this expiry")
    return barchart
