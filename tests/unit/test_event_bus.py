"""
Unit tests for GEXEventBus using fakeredis pub/sub.
"""
import pytest
import fakeredis.aioredis
import asyncio
from STATE.event_bus import GEXEventBus
from schemas.event_bus_events import SessionTransitionEvent
from datetime import datetime

@pytest.mark.asyncio
async def test_publish_subscribe():
    fake_redis = await fakeredis.aioredis.create_redis_pool()
    bus = GEXEventBus()
    bus.redis = fake_redis
    received = {}
    async def handler(data):
        received.update(data)
    await bus.subscribe("session_transition", handler)
    event = SessionTransitionEvent(
        from_session="mid", to_session="power_hour", transitioned_at=datetime.now(), new_poll_tiers={}
    )
    await bus.publish("session_transition", event)
    await asyncio.sleep(0.1)
    assert received["to_session"] == "power_hour"
