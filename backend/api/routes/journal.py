"""
Implements Journal endpoints: GET, POST, PUT /api/v1/journal
"""

from fastapi import APIRouter, HTTPException
from typing import Optional
from datetime import datetime
from state.redis_client import redis
from state.postgres_client import postgres
from schemas.data_contracts import TradeJournalEntry

router = APIRouter()

@router.get("/api/v1/journal", response_model=list[TradeJournalEntry])
async def list_journal_entries(
    ticker: Optional[str] = None,
    session: Optional[str] = None,
    regime: Optional[str] = None,
    personality: Optional[str] = None,
    mode: Optional[str] = None,
    from_date: Optional[str] = None,
    to_date: Optional[str] = None
):
    # Pass filters to Postgres as needed
    return await postgres.list_journal_entries(
        ticker=ticker,
        session=session,
        regime=regime,
        personality=personality,
        mode=mode,
        from_date=from_date,
        to_date=to_date
    )

@router.post("/api/v1/journal", response_model=TradeJournalEntry)
async def create_journal_entry(direction: str, ticker: str = "SPY", notes: Optional[str] = None):
    state = await redis.get_gex_state(ticker)
    if state is None:
        raise HTTPException(503, "No live GEX state available for this instrument")
    # Build entry with all auto-stamped fields from state
    entry = TradeJournalEntry(
        direction=direction,
        ticker=ticker,
        notes=notes,
        timestamp=datetime.utcnow(),
        # ...populate all 23+ fields from state...
    )
    trade_id = await postgres.log_trade_entry(entry)
    entry.id = trade_id
    return entry

@router.put("/api/v1/journal/{id}", response_model=TradeJournalEntry)
async def update_journal_entry(id: int, exit_price: float, notes: Optional[str] = None):
    # Update exit price/notes, compute pnl and hold_minutes
    return await postgres.update_journal_entry(id, exit_price, notes)
