"""
WebSocket endpoint for live GEX state streaming per ticker.
Implements /ws/stream/{ticker} as specified in the API agent system prompt.
"""

import asyncio
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, HTTPException
from state.redis_client import redis
from state.event_bus import event_bus
from schemas.data_contracts import GEXState

router = APIRouter()

@router.websocket("/ws/stream/{ticker}")
async def gex_stream(websocket: WebSocket, ticker: str):
    await websocket.accept()

    # Send current state immediately on connect
    state = await redis.get_gex_state(ticker)
    if state:
        await websocket.send_text(state.model_dump_json())
    else:
        await websocket.send_text('{"error": "No GEX state available"}')

    # Subscribe to gex_updated:{ticker} events
    async def on_gex_updated(channel: str, data: dict):
        state = await redis.get_gex_state(ticker)
        if state:
            await websocket.send_text(state.model_dump_json())

    await event_bus.subscribe(f"gex_updated:{ticker}", on_gex_updated)

    try:
        while True:
            await asyncio.sleep(30)
            await websocket.send_text('{"type":"ping"}')
    except WebSocketDisconnect:
        await event_bus.unsubscribe(f"gex_updated:{ticker}")
