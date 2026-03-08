"""
Implements Providers endpoints: GET /api/v1/providers
"""

from fastapi import APIRouter
from state.redis_client import redis
from schemas.data_contracts import ProviderStatus

router = APIRouter()

@router.get("/api/v1/providers", response_model=dict[str, ProviderStatus])
async def get_providers():
    return await redis.get_all_provider_status()
