"""
Implements Macro Calendar endpoints: GET /api/v1/macro-calendar
"""

from fastapi import APIRouter
from state.redis_client import redis
from schemas.data_contracts import MacroCalendarState

router = APIRouter()

@router.get("/api/v1/macro-calendar", response_model=MacroCalendarState)
async def get_macro_calendar():
    return await redis.get_macro_calendar_state()
