# GEX Tool — Build Order & Dependencies

## Dependency Graph

```
schemas/ (ARCH)
    └── data_contracts.py
    └── redis_schema.md
    └── postgres_schema.sql
    └── event_bus_events.py
         │
         ├── STATE agent (parallel with DATA)
         │     └── redis_client.py
         │     └── postgres_client.py
         │     └── event_bus.py
         │
         ├── DATA agent (parallel with STATE)
         │     └── base.py
         │     └── schwab.py          ← needs redis_client (rate counter)
         │     └── ibkr.py
         │     └── tradier.py
         │     └── router.py          ← needs redis_client + event_bus
         │     └── cache.py           ← needs redis_client
         │     └── ws_monitor.py      ← needs event_bus
         │
         └── CALC agent (needs STATE complete)
               └── greeks.py          ← pure function, no deps
               └── gex.py             ← pure function, no deps
               └── flip.py            ← pure function, no deps
               └── regime.py          ← pure function, no deps
               └── skew.py            ← pure function, no deps
               └── vanna_charm.py     ← pure function, no deps
               └── personality.py     ← pure function, no deps
               └── clusterer.py       ← pure function, no deps
               └── confidence.py      ← needs macro_calendar output
               └── macro_calendar.py  ← pure function, no deps
               └── delta_pressure.py  ← pure function, no deps
               └── unusual_oi.py      ← pure function, no deps
               └── gamma_trap.py      ← pure function, no deps
               └── correlator.py      ← runs after all 4 instruments
               └── pipeline.py        ← needs ALL engines + redis + postgres + event_bus
                    │
                    └── API agent (needs CALC + STATE + DATA all complete)
                          └── routes/* + websockets/* + scheduler.py
                               │
                               └── FRONT agent (needs API routes defined)
                                     └── All React components
```

---

## Week-by-Week Plan

### Week 1 — Foundation (run DATA + STATE in parallel)

**Day 1–2: ARCH (you)**
- [ ] Finalise `schemas/data_contracts.py` — review all models
- [ ] Finalise `schemas/redis_schema.md`
- [ ] Finalise `schemas/postgres_schema.sql`
- [ ] Run `postgres_schema.sql` against local Postgres to verify
- [ ] Run Docker Compose to start Redis + Postgres

**Days 1–5: STATE agent (Gemini Flash or Claude Haiku — fast, boilerplate-heavy)**
- [ ] `redis_client.py` — all typed helpers
- [ ] `postgres_client.py` — all append methods + analytics queries
- [ ] `event_bus.py` — pub/sub wrapper
- [ ] `session_manager.py` — session clock + poll tier manager
- [ ] Tests: all with `fakeredis` and `asyncpg` mock

**Days 1–5: DATA agent (Gemini 1.5 Pro — large context for API docs)**
- [ ] `base.py` — abstract interface
- [ ] `schwab.py` — chain, bars, quote, WebSocket Level 1
- [ ] `ibkr.py` — via ib_insync
- [ ] `tradier.py` — fallback
- [ ] `router.py` — failover + rate limiting
- [ ] `cache.py` — delta-update diff
- [ ] `ws_monitor.py` — price threshold events
- [ ] Tests: all with mock HTTP responses

### Week 2 — Computation Core (CALC agent — Claude Sonnet, best reasoning)

**Priority 1 (Days 1–3): Core engines — pure functions, testable immediately**
- [ ] `greeks.py` — BS IV solver + vanna + charm (NumPy vectorised)
- [ ] `gex.py` — Mode A/B/C GEX calculation
- [ ] `flip.py` — Structural + Live Flip + Vol Trigger + Flip Pressure
- [ ] `regime.py` — Vol Regime Classifier (5 regimes)
- [ ] Tests: fixture chain data, verify against SpotGamma reference numbers

**Priority 2 (Days 3–5): Supporting engines**
- [ ] `skew.py` — 25-delta risk reversal + RV vs IV
- [ ] `vanna_charm.py` — Net exposures + Greek Dominance %
- [ ] `personality.py` — Market Personality Tag
- [ ] `clusterer.py` — Level Ladder + secondary walls + void zones
- [ ] `confidence.py` + `macro_calendar.py`
- [ ] `delta_pressure.py` + `unusual_oi.py` + `gamma_trap.py` + `correlator.py`

**Day 5: Integration**
- [ ] `pipeline.py` — wire all engines in sequence
- [ ] Integration test: feed fixture chain → get GEXState out → verify all fields populated

### Week 3 — API + Initial Frontend (API + FRONT in parallel after pipeline works)

**API agent (Days 1–3 — GPT-4o, excellent FastAPI patterns)**
- [ ] Core routes: `/gex`, `/flip`, `/regime`, `/skew`, `/session`
- [ ] WebSocket streams: `/ws/stream/{ticker}`, `/ws/alerts`
- [ ] Scheduler: session open tasks, health checks, heartbeat

**API agent (Days 3–5)**
- [ ] Remaining routes: journal, analytics, backtest, positions, macro, opex
- [ ] Auto-stamp journal POST endpoint
- [ ] Integration tests: mock Redis/Postgres

**FRONT agent (Days 2–5 — start as soon as first API routes are confirmed)**
- [ ] Project setup: Vite + React + TypeScript + Tailwind + shadcn
- [ ] Types from data_contracts.py
- [ ] Zustand store + WebSocket hook
- [ ] InstrumentSelector + SessionIndicator
- [ ] MainChart + GEXOverlayLayer (critical path)

### Week 4 — Full Dashboard + Integration Testing

**FRONT agent (Days 1–3)**
- [ ] SidePanel: FlipLevelPanel, LevelLadderPanel, KeyLevelsPanel
- [ ] EnvironmentPanel: VolRegimeBadge, GreekDominanceBar, PersonalityBadge
- [ ] GEXBarChart with multi-expiry toggle
- [ ] AlertPanel + MacroEventBanner
- [ ] DeltaPressurePanel + ModeSelector

**ARCH (Days 3–5) — Integration**
- [ ] Wire DATA → CALC → STATE → API → FRONT end-to-end with live Schwab data
- [ ] Verify GEXState flowing from chain pull to browser in < 5 seconds
- [ ] Run IWM GEX levels vs SpotGamma reference — verify within 10% on key levels
- [ ] Fix any contract mismatches between agents

---

## Critical Dependencies (things that block other things)

| Blocker | Blocked | Notes |
|---|---|---|
| `data_contracts.py` finalised | ALL agents | Do this first before spawning any agent |
| `redis_client.py` complete | `router.py`, `pipeline.py` | DATA and CALC both need it |
| `postgres_schema.sql` applied | `postgres_client.py` | Can't test writes without tables |
| `pipeline.py` complete | API routes | API reads from Redis which CALC writes |
| `GET /api/v1/gex/{ticker}` working | All FRONT components | FRONT reads from this |
| WebSocket `/ws/stream/{ticker}` working | Live dashboard UX | Without it, dashboard is polling |

---

## Parallel Work That Can Happen Simultaneously

| Pair | Notes |
|---|---|
| STATE + DATA | Both depend only on schemas — no dependency on each other |
| CALC pure functions | greeks.py through personality.py are pure — no deps on STATE/DATA |
| API core routes + FRONT setup | FRONT can build with mock data while API is finalising |
| CALC tests + DATA tests | Both can run independently from day 1 |

---

## LLM Assignments by Reasoning Requirement

| Module | Why This LLM |
|---|---|
| `greeks.py` | Claude Sonnet — complex BS math, NumPy vectorisation |
| `gex.py`, `flip.py`, `regime.py` | Claude Sonnet — core GEX logic, needs full doc context |
| `router.py`, `cache.py` | Gemini 1.5 Pro — large context for API docs, good at async Python |
| `redis_client.py`, `postgres_client.py` | Gemini Flash / Claude Haiku — boilerplate, fast |
| `scheduler.py`, API routes | GPT-4o — excellent FastAPI/APScheduler patterns |
| React components, Zustand | GPT-4o or Claude Sonnet — strong TypeScript/React |
| `pipeline.py` | Claude Sonnet — needs to know all engines and their signatures |
| `correlator.py`, `personality.py` | Claude Sonnet — needs GEX domain reasoning |
