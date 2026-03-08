"""
WebSocket endpoint for real-time alert streaming.
Implements /ws/alerts as specified in the API agent system prompt.
"""

import asyncio
import json
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from state.redis_client import redis
from state.event_bus import event_bus

router = APIRouter()

@router.websocket("/ws/alerts")
async def alert_stream(websocket: WebSocket):
    await websocket.accept()

    # Send recent alerts immediately on connect
    recent = await redis.get_recent_alerts(n=20)
    for alert in recent:
        await websocket.send_text(alert.model_dump_json())

    # Subscribe to alert_fired events
    async def on_alert(channel: str, data: dict):
        await websocket.send_text(json.dumps(data))

    await event_bus.subscribe("alert_fired", on_alert)

    try:
        while True:
            await asyncio.sleep(30)
            await websocket.send_text('{"type":"ping"}')
    except WebSocketDisconnect:
        await event_bus.unsubscribe("alert_fired")
