"""
Implements Alerts endpoints: GET /api/v1/alerts
"""

from fastapi import APIRouter
from state.redis_client import redis
from schemas.data_contracts import Alert

router = APIRouter()

@router.get("/api/v1/alerts", response_model=list[Alert])
async def get_alerts():
    return await redis.get_recent_alerts(n=50)
