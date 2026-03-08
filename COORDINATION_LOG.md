# GEX Tool — Coordination Log

## How To Use This File
Update this file after every agent session. It is your single source of truth for what's done, what's in progress, and what's blocked. Review it before starting any new session.

---

## Status Legend
- ✅ Complete + tested
- 🔨 In progress (which agent, which session)
- ⏳ Ready to start (dependencies met)
- 🔒 Blocked (waiting for dependency)
- ❌ Issue found (describe in Notes)

---

## Schema Layer (ARCH)

| File | Status | Last Updated | Notes |
|---|---|---|---|
| `schemas/data_contracts.py` | ⏳ | — | Review all models before spawning agents |
| `schemas/redis_schema.md` | ⏳ | — | |
| `schemas/postgres_schema.sql` | ⏳ | — | Run against local Postgres to verify |
| `schemas/event_bus_events.py` | ⏳ | — | |

---

## STATE Agent Modules

| File | Status | Last Updated | Notes |
|---|---|---|---|
| `backend/state/redis_client.py` | 🔒 | — | Needs schemas finalised |
| `backend/state/postgres_client.py` | 🔒 | — | Needs schemas + SQL applied |
| `backend/state/event_bus.py` | 🔒 | — | |
| `backend/state/session_manager.py` | 🔒 | — | |

---

## DATA Agent Modules

| File | Status | Last Updated | Notes |
|---|---|---|---|
| `backend/providers/base.py` | 🔒 | — | Needs schemas finalised |
| `backend/providers/schwab.py` | 🔒 | — | Needs base.py + redis_client |
| `backend/providers/ibkr.py` | 🔒 | — | |
| `backend/providers/tradier.py` | 🔒 | — | |
| `backend/providers/router.py` | 🔒 | — | Needs all providers + redis + event_bus |
| `backend/providers/cache.py` | 🔒 | — | Needs redis_client |
| `backend/providers/ws_monitor.py` | 🔒 | — | Needs event_bus |

---

## CALC Agent Modules

| File | Status | Last Updated | Notes |
|---|---|---|---|
| `backend/engines/greeks.py` | 🔒 | — | Needs schemas finalised — then pure function, no other deps |
| `backend/engines/gex.py` | 🔒 | — | Needs greeks.py |
| `backend/engines/flip.py` | 🔒 | — | Needs gex.py |
| `backend/engines/regime.py` | 🔒 | — | Needs greeks.py |
| `backend/engines/skew.py` | 🔒 | — | Needs greeks.py |
| `backend/engines/vanna_charm.py` | 🔒 | — | Needs greeks.py |
| `backend/engines/personality.py` | 🔒 | — | Needs gex.py + vanna_charm.py |
| `backend/engines/clusterer.py` | 🔒 | — | Needs gex.py |
| `backend/engines/confidence.py` | 🔒 | — | Needs macro_calendar.py |
| `backend/engines/macro_calendar.py` | 🔒 | — | Pure function, no deps |
| `backend/engines/delta_pressure.py` | 🔒 | — | Needs greeks.py |
| `backend/engines/unusual_oi.py` | 🔒 | — | Needs gex.py |
| `backend/engines/gamma_trap.py` | 🔒 | — | Needs gex.py |
| `backend/engines/correlator.py` | 🔒 | — | Needs personality.py (all 4 instruments) |
| `backend/engines/pipeline.py` | 🔒 | — | Needs ALL engines + redis + postgres + event_bus |

---

## API Agent Modules

| File | Status | Last Updated | Notes |
|---|---|---|---|
| `backend/api/routes/gex.py` | 🔒 | — | Needs pipeline.py complete |
| `backend/api/routes/flip.py` | 🔒 | — | |
| `backend/api/routes/regime.py` | 🔒 | — | |
| `backend/api/routes/skew.py` | 🔒 | — | |
| `backend/api/routes/session.py` | 🔒 | — | Needs session_manager.py |
| `backend/api/routes/macro.py` | 🔒 | — | |
| `backend/api/routes/opex.py` | 🔒 | — | |
| `backend/api/routes/journal.py` | 🔒 | — | Needs postgres_client |
| `backend/api/routes/analytics.py` | 🔒 | — | Needs journal data |
| `backend/api/routes/backtest.py` | 🔒 | — | Needs postgres_client |
| `backend/api/routes/positions.py` | 🔒 | — | Needs router.py |
| `backend/api/routes/alerts.py` | 🔒 | — | |
| `backend/api/routes/providers.py` | 🔒 | — | Needs router.py |
| `backend/api/websockets/stream.py` | 🔒 | — | Needs event_bus + redis_client |
| `backend/api/websockets/alerts.py` | 🔒 | — | Needs redis_client |
| `backend/api/scheduler.py` | 🔒 | — | Needs router + redis + postgres |

---

## FRONT Agent Components

| Component | Status | Last Updated | Notes |
|---|---|---|---|
| Types (`src/types/gex.ts`) | 🔒 | — | Needs data_contracts.py finalised |
| Zustand store | 🔒 | — | Needs types |
| useGEXStream hook | 🔒 | — | Needs /ws/stream/{ticker} working |
| InstrumentSelector | 🔒 | — | |
| SessionIndicator | 🔒 | — | Needs /api/v1/session |
| MainChart | 🔒 | — | |
| GEXOverlayLayer | 🔒 | — | Needs /api/v1/gex/{ticker} |
| FlipLevelPanel | 🔒 | — | |
| LevelLadderPanel | 🔒 | — | |
| EnvironmentPanel | 🔒 | — | |
| PersonalityBadge | 🔒 | — | |
| GEXBarChart | 🔒 | — | |
| AlertPanel | 🔒 | — | Needs /ws/alerts |
| MacroEventBanner | 🔒 | — | |
| DeltaPressurePanel | 🔒 | — | |
| ModeSelector | 🔒 | — | |
| TradeJournalModal | 🔒 | — | Needs POST /api/v1/journal |
| AnalyticsTab | 🔒 | — | Needs /api/v1/analytics |

---

## Integration Milestones

| Milestone | Status | Date Achieved | Notes |
|---|---|---|---|
| Schemas finalised + reviewed | ⏳ | — | |
| Redis + Postgres running locally | ⏳ | — | `docker compose up` |
| `pipeline.py` producing valid GEXState from fixture chain | ⏳ | — | |
| Live Schwab chain → GEXState in Redis (first live data) | ⏳ | — | |
| API /api/v1/gex/SPY returning live data | ⏳ | — | |
| WebSocket stream pushing to browser | ⏳ | — | |
| Full dashboard visible in browser | ⏳ | — | |
| IWM levels validated against SpotGamma reference | ⏳ | — | |
| First trade journal entry created | ⏳ | — | |

---

## Open Issues

_(Add issues here as they arise during development)_

| # | Issue | Agent | Status | Resolution |
|---|---|---|---|---|
| — | — | — | — | — |

---

## Contract Change Requests

_(When an agent requests a change to schemas/data_contracts.py, log it here for ARCH review)_

| # | Requested By | Change | Status | Decision |
|---|---|---|---|---|
| — | — | — | — | — |
