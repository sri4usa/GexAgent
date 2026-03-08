"""
Implements Positions endpoints: GET /api/v1/positions
"""

from fastapi import APIRouter
from state.redis_client import redis
from schemas.data_contracts import StandardPosition

router = APIRouter()

@router.get("/api/v1/positions", response_model=list[StandardPosition])
async def get_positions():
    return await redis.get_positions()
