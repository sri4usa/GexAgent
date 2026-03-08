"""
Implements Unusual OI endpoints: GET /api/v1/unusual-oi/{ticker}
"""

from fastapi import APIRouter, HTTPException
from backend.state.redis_client import redis
from schemas.data_contracts import UnusualOIItem

router = APIRouter(prefix="/api/v1")

@router.get("/unusual-oi/{ticker}", response_model=list[UnusualOIItem])
async def get_unusual_oi(ticker: str):
    items = await redis.get_unusual_oi(ticker)
    if items is None:
        raise HTTPException(404, "No unusual OI data available for this instrument")
    return items
