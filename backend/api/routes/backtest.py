"""
Implements Backtest endpoints: GET /api/v1/backtest/{ticker}
"""

from fastapi import APIRouter
from state.postgres_client import postgres
from schemas.data_contracts import BacktestSession

router = APIRouter()

@router.get("/api/v1/backtest/{ticker}", response_model=BacktestSession)
async def get_backtest_session(ticker: str, date: str, speed: int = 10):
    return await postgres.get_backtest_session_metadata(ticker, date, speed)
