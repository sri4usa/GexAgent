# GEX Tool â€” Copilot Instructions

## Project
Enterprise-grade personal intraday GEX analysis tool for US equity options.
Instruments: SPY, SPX/SPXW, QQQ, IWM.

## Universal Rules (apply everywhere)
- All shared models live in schemas/data_contracts.py â€” never define duplicates
- All shared events live in schemas/event_bus_events.py
- SPX AM contracts: is_spxw=False (3rd Friday monthly, settles at open)
- SPXW PM contracts: is_spxw=True (all other 0DTE, settles 4pm)
- Use Pydantic v2 throughout. NumPy for vectorised calculations.
- Use asyncpg for Postgres. Use aioredis for Redis.

## Folder Ownership â€” What Lives Where
- backend/providers/  -> data ingestion, provider normalisation, rate limiting
- backend/engines/    -> pure computation functions, no side effects, no I/O
- backend/state/      -> Redis + Postgres + event bus wrappers only
- backend/api/        -> FastAPI routes + WebSocket + scheduler, no calculations
- frontend/src/       -> React display only, never calculates, all data from API

## Cross-Folder Rules
- backend/engines/ never imports from providers/, state/, or api/
- backend/api/ never calculates â€” only reads from state/ and returns
- frontend/ never calculates â€” all values come from API or WebSocket
- schemas/ is imported by everyone â€” never import in the other direction
