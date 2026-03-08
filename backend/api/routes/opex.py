"""
Implements OpEx Calendar endpoints: GET /api/v1/opex-calendar
"""

from fastapi import APIRouter
from state.redis_client import redis
from schemas.data_contracts import OpexCalendarState

router = APIRouter()

@router.get("/api/v1/opex-calendar", response_model=OpexCalendarState)
async def get_opex_calendar():
    return await redis.get_opex_calendar_state()
