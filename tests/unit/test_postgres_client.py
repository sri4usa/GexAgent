"""
Unit tests for GEXPostgresClient using asyncpg mock.
"""
import pytest
from unittest.mock import AsyncMock, patch
from STATE.postgres_client import GEXPostgresClient
from schemas.data_contracts import GEXState, TradeJournalEntry, Alert
from datetime import datetime

@pytest.fixture
async def pg_client():
    client = GEXPostgresClient()
    client.pool = AsyncMock()
    yield client

def test_log_gex_state(pg_client):
    state = GEXState(
        ticker="SPY", spot=500.0, computed_at=datetime.now(), session="mid", mode="A", provider="schwab",
        net_gex=1.0, normalized_gex_score=0.0, bar_chart=None, flip_levels=None, key_levels=None, level_ladder=[],
        vol_regime="CALM", regime_confidence="HIGH", greek_dominance={}, market_personality="STANDARD",
        vanna_gex_ratio=0.0, vanna_exposure=0.0, charm_exposure=0.0, put_call_skew_pct=0.0, skew_regime="BALANCED",
        rv_iv_spread=0.0, delta_pressure_score=0.0, delta_pressure_direction="neutral", flip_pressure="LOW",
        level_confidence="HIGH", confidence_factors={}, macro_event_flag=None, macro_event_minutes=None,
        opex_days=0, opex_week=False, was_published=True
    )
    with patch.object(pg_client.pool, 'acquire', AsyncMock()):
        assert asyncio.run(pg_client.log_gex_state(state)) is None
