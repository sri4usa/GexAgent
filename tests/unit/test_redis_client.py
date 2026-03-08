"""
Unit tests for GEXRedisClient using fakeredis.
"""
import pytest
import fakeredis.aioredis
import asyncio
from STATE.redis_client import GEXRedisClient
from schemas.data_contracts import GEXState, MacroCalendarState, ProviderStatus, CrossInstrumentState, Alert
from datetime import datetime

@pytest.fixture
async def redis_client(monkeypatch):
    fake_redis = await fakeredis.aioredis.create_redis_pool()
    monkeypatch.setattr(GEXRedisClient, 'connect', lambda self: setattr(self, 'redis', fake_redis))
    client = GEXRedisClient()
    await client.connect()
    yield client
    await fake_redis.flushall()
    await fake_redis.close()

def test_set_get_gex_state(redis_client):
    # Minimal round-trip test
    state = GEXState(
        ticker="SPY", spot=500.0, computed_at=datetime.now(), session="mid", mode="A", provider="schwab",
        net_gex=1.0, normalized_gex_score=0.0, bar_chart=None, flip_levels=None, key_levels=None, level_ladder=[],
        vol_regime="CALM", regime_confidence="HIGH", greek_dominance={}, market_personality="STANDARD",
        vanna_gex_ratio=0.0, vanna_exposure=0.0, charm_exposure=0.0, put_call_skew_pct=0.0, skew_regime="BALANCED",
        rv_iv_spread=0.0, delta_pressure_score=0.0, delta_pressure_direction="neutral", flip_pressure="LOW",
        level_confidence="HIGH", confidence_factors={}, macro_event_flag=None, macro_event_minutes=None,
        opex_days=0, opex_week=False, was_published=True
    )
    asyncio.run(redis_client.set_gex_state("SPY", state))
    loaded = asyncio.run(redis_client.get_gex_state("SPY"))
    assert loaded.ticker == "SPY"
