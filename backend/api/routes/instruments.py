"""
Implements Instruments endpoints: GET /api/v1/instruments
"""

from fastapi import APIRouter
from schemas.data_contracts import Instrument

router = APIRouter(prefix="/api/v1")

@router.get("/instruments", response_model=list[str])
async def get_instruments():
    return [i.value for i in Instrument]
