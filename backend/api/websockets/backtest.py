"""
WebSocket endpoint for backtest session replay.
Implements /ws/backtest/{ticker} as specified in the API agent system prompt.
"""

import asyncio
import json
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from state.postgres_client import postgres

router = APIRouter()

@router.websocket("/ws/backtest/{ticker}")
async def backtest_stream(websocket: WebSocket, ticker: str, date: str, speed: int = 10):
    await websocket.accept()

    # Load Postgres log for ticker + date
    records = await postgres.get_backtest_sessions(ticker, date)

    # Replay at speed multiplier
    for i, record in enumerate(records):
        if i > 0:
            gap_seconds = (record["recorded_at"] - records[i-1]["recorded_at"]).total_seconds()
            await asyncio.sleep(gap_seconds / speed)
        await websocket.send_text(json.dumps(record))
