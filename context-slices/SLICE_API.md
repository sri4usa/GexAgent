# CONTEXT SLICE — API AGENT
## What this agent needs to know from GEX_Tool_Master_Context_v1.3

---

## Your Domain

You are building the FastAPI layer. You are a thin, typed translation layer between the state layer (Redis + Postgres) and the outside world (frontend, WebSocket clients, scheduler). You never calculate anything. You never write business logic. If you find yourself computing a GEX level or determining a vol regime, stop — that belongs in CALC.

Your two hardest responsibilities are:
1. The **trade journal POST endpoint** — it must auto-stamp 23+ fields from the current GEXState at the moment of entry. Get this right or every analytics query is corrupt.
2. The **WebSocket broadcaster** — it must push GEXState updates to connected clients within 2 seconds of a pipeline cycle completing.

---

## Section 9 — Full API Specification

### 9.1 REST Endpoints

```
GET  /api/v1/instruments
     → list[str]   # ["SPY", "SPX", "QQQ", "IWM"]

GET  /api/v1/gex/{ticker}
     → GEXState    # full live state from Redis gex_state:{ticker}

GET  /api/v1/gex/{ticker}/expiry/{expiry}
     → GEXBarChart  # filtered to single expiry date (YYYY-MM-DD)

GET  /api/v1/flip/{ticker}
     → FlipLevels   # structural_flip, live_flip, vol_trigger, contested_zone

GET  /api/v1/skew/{ticker}
     → {put_call_skew_pct, skew_regime, rv_iv_spread, atm_iv}

GET  /api/v1/regime/{ticker}
     → {vol_regime, regime_confidence, greek_dominance, market_personality,
        vanna_gex_ratio, vanna_exposure, charm_exposure}

GET  /api/v1/delta-pressure/{ticker}
     → {score, direction, cumulative_sum, session_start_value, history: list}

GET  /api/v1/unusual-oi/{ticker}
     → list[{strike, expiry, option_type, volume_oi_ratio, distance_from_spot}]

GET  /api/v1/session
     → {current_session, session_start, next_session, next_session_start,
        minutes_to_next, poll_tiers}

GET  /api/v1/macro-calendar
     → MacroCalendarState   # next_event, minutes_to_event, proximity_label

GET  /api/v1/opex-calendar
     → {next_expiry, days_to_expiry, opex_week, upcoming: list[{date, dte, type}]}

GET  /api/v1/positions
     → list[StandardPosition]   # from active brokerage via DATA router

GET  /api/v1/alerts
     → list[Alert]   # last 50 from Redis alert_history

GET  /api/v1/providers
     → dict[str, ProviderStatus]   # all providers keyed by name

GET  /api/v1/journal
     ?ticker=SPY&session=morning&regime=CALM&personality=GAMMA_MAGNET
     &mode=A&from=2025-01-01&to=2025-01-31
     → list[TradeJournalEntry]

POST /api/v1/journal
     body: {direction: str, ticker: str, notes: Optional[str]}
     → TradeJournalEntry   # with id + all auto-stamped fields

PUT  /api/v1/journal/{id}
     body: {exit_price: float, notes: Optional[str]}
     → TradeJournalEntry   # updated with pnl + hold_minutes computed

GET  /api/v1/analytics
     ?ticker=&from=&to=&regime=&personality=&mode=&session=
     → AnalyticsResult   # win rates, avg pnl grouped by 8 dimensions

GET  /api/v1/backtest/{ticker}
     ?date=2025-01-15&speed=10   # speed = replay multiplier (1x, 5x, 10x, 60x)
     → BacktestSession   # metadata; actual replay happens via WebSocket

WS   /ws/stream/{ticker}
     → pushes GEXState JSON on every pipeline cycle update

WS   /ws/alerts
     → pushes Alert JSON in real-time as alerts fire
```

### 9.2 Response Models (all typed)

Every endpoint returns a Pydantic model. No raw dicts. If a model doesn't exist in `schemas/data_contracts.py`, propose it to ARCH before implementing.

Key response models to define in `backend/api/models/responses.py` (thin wrappers not in data_contracts):

```python
class AnalyticsResult(BaseModel):
    total_trades:      int
    total_pnl:         float
    avg_pnl:           float
    win_rate:          float
    by_regime:         dict[str, dict]    # regime → {count, win_rate, avg_pnl}
    by_personality:    dict[str, dict]    # personality → {count, win_rate, avg_pnl}
    by_session:        dict[str, dict]
    by_mode:           dict[str, dict]
    above_flip_stats:  dict              # {count, win_rate, avg_pnl}
    below_flip_stats:  dict
    in_contested_zone: dict
    pin_reliability:   dict              # {strong_pin_count, held_count, held_rate}
    delta_pressure_alignment: dict      # {aligned_count, misaligned_count, aligned_win_rate}

class BacktestSession(BaseModel):
    ticker:         str
    date:           str
    record_count:   int
    session_start:  datetime
    session_end:    datetime
    ws_channel:     str    # "backtest:{ticker}:{date}" — client subscribes here
    speed:          int
```

---

## Section 9.3 — Background Scheduler (APScheduler)

Use `apscheduler` with `AsyncIOScheduler`. All tasks are async.

```python
# scheduler.py — all tasks

@scheduler.scheduled_job('cron', hour=9, minute=28, timezone='US/Eastern')
async def pre_session_open():
    """Runs 2 minutes before market open. Warms up state."""
    # 1. Pull fresh OCC OI from DATA router → trigger CALC structural flip recompute
    #    POST to internal /internal/trigger-structural-flip/{ticker} for each instrument
    # 2. Compute expected move: ATM straddle price from chain → store in Redis
    # 3. Refresh OpEx calendar (days-to-expiry counts)
    # 4. Load macro_events.json → compute MacroCalendarState → write to Redis
    # 5. Fetch risk-free rate from FRED if not cached today
    #    GET https://api.stlouisfed.org/fred/series/observations
    #    ?series_id=DTB3&api_key={FRED_KEY}&sort_order=desc&limit=1
    # 6. Transition session_context to "morning" via session_manager

@scheduler.scheduled_job('cron', hour=10, minute=30, timezone='US/Eastern')
async def mid_session_transition():
    await session_manager.on_session_transition(Session.MORNING, Session.MID)

@scheduler.scheduled_job('cron', hour=15, minute=0, timezone='US/Eastern')
async def power_hour_transition():
    await session_manager.on_session_transition(Session.MID, Session.POWER_HOUR)

@scheduler.scheduled_job('cron', hour=16, minute=5, timezone='US/Eastern')
async def session_close_cleanup():
    # 1. Flush live Redis keys: await redis.flush_session_state()
    # 2. Insert session_log row summarising the day
    # 3. Log session summary to Postgres
    # 4. Transition session_context to "after_hours"

@scheduler.scheduled_job('interval', minutes=30)
async def rv_calculation():
    """Compute realised volatility from intraday bars."""
    for ticker in ["SPY", "SPX", "QQQ", "IWM"]:
        bars = await data_router.get_intraday_bars(ticker, timeframe="5m")
        # Compute 5-day and 20-day RV (annualised)
        # rv_5d = std(log_returns[-5d]) * sqrt(252)
        # rv_20d = std(log_returns[-20d]) * sqrt(252)
        # Write to Redis: rv_state:{ticker} → {rv_5d, rv_20d, computed_at}

@scheduler.scheduled_job('interval', seconds=60)
async def provider_health_check():
    for provider in [Provider.SCHWAB, Provider.IBKR, Provider.TRADIER]:
        is_healthy = await data_router.health_check(provider)
        status = ProviderStatus(provider=provider, is_healthy=is_healthy, ...)
        await redis.set_provider_status(status)

@scheduler.scheduled_job('interval', minutes=2)
async def heartbeat_gex_refresh():
    """Ensures levels refresh even in quiet markets with no WebSocket triggers."""
    for ticker in ["SPY", "SPX", "QQQ", "IWM"]:
        await internal_trigger_chain_pull(ticker)
```

---

## Section 20 — Trade Journal Auto-Stamp (Critical)

The POST /api/v1/journal endpoint is the most complex route. It must:

1. Read the **current** GEXState from Redis at the exact moment the request arrives
2. Auto-stamp all 23+ fields from that state
3. Write to Postgres via `postgres_client.log_trade_entry()`
4. Return the full entry with `id`

```python
@router.post("/api/v1/journal", response_model=TradeJournalEntry)
async def create_journal_entry(
    direction: str,
    ticker: str = "SPY",
    notes: Optional[str] = None
):
    # 1. Get current state — must be fresh
    state = await redis.get_gex_state(ticker)
    if state is None:
        raise HTTPException(503, "No live GEX state available for this instrument")

    # 2. Build entry — every field explicitly mapped
    entry = TradeJournalEntry(
        direction=direction,
        ticker=ticker,
        notes=notes,
        timestamp=datetime.utcnow(),
        session=state.session,
        entry_price=state.spot,
        calculation_mode=state.mode,
        vol_regime=state.vol_regime,
        regime_confidence=state.regime_confidence,
        greek_dominance_primary=max(state.greek_dominance, key=state.greek_dominance.get),
        greek_pct=state.greek_dominance,
        market_personality=state.market_personality,
        net_gex_direction="long" if state.net_gex > 0 else "short",
        normalized_gex_score=state.normalized_gex_score,
        structural_flip=state.flip_levels.structural_flip,
        structural_flip_distance=state.spot - state.flip_levels.structural_flip,
        live_flip=state.flip_levels.live_flip,
        live_flip_distance=state.spot - state.flip_levels.live_flip,
        vol_trigger=state.flip_levels.vol_trigger,
        vol_trigger_distance=state.spot - state.flip_levels.vol_trigger,
        delta_pressure_score=state.delta_pressure_score,
        delta_pressure_direction=state.delta_pressure_direction,
        put_call_skew_regime=state.skew_regime,
        flip_pressure=state.flip_levels.flip_pressure,
        in_contested_zone=(
            state.flip_levels.contested_zone_low <= state.spot
            <= state.flip_levels.contested_zone_high
        ),
        gamma_trap_active=False,        # populated from UnusualOI/GammaTrap state
        gamma_trap_strike=None,
        level_confidence=state.level_confidence,
        level_confidence_reason=str(state.confidence_factors),
        macro_event_flag=state.macro_event_flag,
        nearest_pin_strike=state.key_levels.gamma_pin,
        nearest_pin_strength=state.key_levels.pin_strength,
        nearest_wall_strike=state.key_levels.primary_call_wall
            if state.spot < state.flip_levels.live_flip
            else state.key_levels.primary_put_wall,
        nearest_wall_type="call_wall" if state.spot < state.flip_levels.live_flip
            else "put_wall",
        nearest_wall_distance=abs(state.spot - state.key_levels.primary_call_wall),
        expected_move_upper=0.0,   # from Redis rv_state if available
        expected_move_lower=0.0,
    )

    # 3. Write to Postgres
    trade_id = await postgres.log_trade_entry(entry)
    entry.id = trade_id
    return entry
```

---

## Section 10.3 — Alert System

The Alert Manager listens to the event bus and fires alerts. Implement as a background service started at app startup.

```python
# backend/api/alerts/manager.py

class AlertManager:
    """Subscribes to all alert-trigger channels, creates Alert objects, pushes to Redis."""

    ALERT_RULES = [
        # (channel_pattern, handler_method)
        ("price_flip_crossed:*",    handle_flip_crossed),
        ("pin_break:*",             handle_pin_break),
        ("put_wall_approach:*",     handle_put_wall_approach),
        ("gamma_trap:*",            handle_gamma_trap),
        ("unusual_oi:*",            handle_unusual_oi),
        ("macro_event_imminent",    handle_macro_event),
        ("regime_changed:*",        handle_regime_change),
        ("personality_changed:*",   handle_personality_change),
        ("provider_failover",       handle_provider_failover),
    ]

    async def handle_flip_crossed(self, channel: str, data: dict):
        ticker = channel.split(":")[1]
        flip_type = data["flip_type"]   # "live" or "structural"
        alert = Alert(
            alert_id=str(uuid4()),
            ticker=ticker,
            alert_type=f"{flip_type.upper()}_FLIP_CROSSED",
            color="RED",
            priority="critical",
            message=f"{ticker} crossed {flip_type} flip at {data['flip_level']:.2f}",
            triggered_at=datetime.utcnow(),
            context=data
        )
        await redis.push_alert(alert)
        await postgres.log_alert(alert)
```

**Alert priority mapping (from Section 10.3 of master doc):**

| Alert Type | Color | Priority |
|---|---|---|
| LIVE_FLIP_CROSSED | RED | critical |
| STRUCTURAL_FLIP_CROSSED | RED | critical |
| VOL_TRIGGER_BREACHED | RED | critical |
| MACRO_EVENT_IMMINENT (<15min) | RED | critical |
| PUT_WALL_ACCELERATION | ORANGE | high |
| PIN_BREAK | ORANGE | high |
| GAMMA_TRAP_SETUP | ORANGE | high |
| CONTESTED_ZONE_ENTRY | AMBER | medium |
| SKEW_REGIME_SHIFT | AMBER | medium |
| FLIP_PRESSURE_HIGH | AMBER | medium |
| STRONG_PIN_FORMING | BLUE | medium |
| BOTH_FLIPS_CONVERGING | BLUE | low |
| UNUSUAL_OI_SPIKE | YELLOW | info |
| VOL_REGIME_CHANGE | WHITE | info |
| LEVEL_CONFIDENCE_DROPPED | YELLOW | info |
| PROVIDER_FAILOVER | YELLOW | info |
| EXPECTED_MOVE_BOUNDARY | PURPLE | low |

---

## Section 9 — WebSocket Architecture

### /ws/stream/{ticker} — Live GEX Stream

```python
@app.websocket("/ws/stream/{ticker}")
async def gex_stream(websocket: WebSocket, ticker: str):
    await websocket.accept()

    # Send current state immediately on connect
    state = await redis.get_gex_state(ticker)
    if state:
        await websocket.send_text(state.model_dump_json())

    # Subscribe to gex_updated:{ticker} events
    async def on_gex_updated(channel: str, data: dict):
        state = await redis.get_gex_state(ticker)
        if state:
            await websocket.send_text(state.model_dump_json())

    await event_bus.subscribe(f"gex_updated:{ticker}", on_gex_updated)

    try:
        while True:
            # Keep connection alive, handle client disconnects
            await asyncio.sleep(30)
            await websocket.send_text('{"type":"ping"}')
    except WebSocketDisconnect:
        await event_bus.unsubscribe(f"gex_updated:{ticker}")
```

### /ws/alerts — Real-Time Alert Stream

```python
@app.websocket("/ws/alerts")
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
    # ... keep-alive loop
```

### /ws/backtest/{ticker} — Session Replay WebSocket

```python
@app.websocket("/ws/backtest/{ticker}")
async def backtest_stream(websocket: WebSocket, ticker: str,
                           date: str, speed: int = 10):
    await websocket.accept()

    # Load Postgres log for ticker + date
    records = await postgres.get_backtest_sessions(ticker, date)

    # Replay at speed multiplier
    for i, record in enumerate(records):
        if i > 0:
            gap_seconds = (
                records[i]["recorded_at"] - records[i-1]["recorded_at"]
            ).total_seconds()
            await asyncio.sleep(gap_seconds / speed)

        # Send same GEXState JSON format as live stream
        await websocket.send_text(json.dumps(record))
```

---

## Section 11 — Macro Calendar Implementation

```python
# config/macro_events.json structure:
{
  "events": [
    {
      "event": "FOMC",
      "date": "2025-01-29",
      "time": "14:00",
      "impact": "HIGH"
    },
    {
      "event": "CPI",
      "date": "2025-01-15",
      "time": "08:30",
      "impact": "HIGH"
    }
  ]
}

# scheduler loads this at session open:
def compute_macro_calendar_state(events: list[MacroEvent]) -> MacroCalendarState:
    now = datetime.now(tz=eastern)
    upcoming = [e for e in events if e datetime > now]
    if not upcoming:
        return MacroCalendarState(proximity_label="NONE", ...)

    next_event = min(upcoming, key=lambda e: e.datetime)
    minutes_away = (next_event.datetime - now).total_seconds() / 60

    proximity_label = (
        "IMMINENT"   if minutes_away < 15  else
        "APPROACHING" if minutes_away < 120 else
        "NONE"
    )
    reliability_modifier = (
        "OVERRIDE_LOW"     if minutes_away < 15  else
        "REDUCE_ONE_TIER"  if minutes_away < 120 else
        "NONE"
    )
    return MacroCalendarState(
        next_event=next_event,
        minutes_to_event=int(minutes_away),
        proximity_label=proximity_label,
        reliability_modifier=reliability_modifier
    )
```

---

## Section 11 — Performance Analytics Queries

The 8 analytics dimensions from the master doc, implemented as SQL in `postgres_client.get_journal_stats()`:

```sql
-- Win rate by vol regime
SELECT vol_regime, COUNT(*) as trades,
       AVG(CASE WHEN pnl > 0 THEN 1.0 ELSE 0.0 END) as win_rate,
       AVG(pnl) as avg_pnl
FROM trade_journal WHERE exit_price IS NOT NULL
GROUP BY vol_regime;

-- Win rate above vs below flip
SELECT
  CASE WHEN entry_price > live_flip THEN 'above_flip' ELSE 'below_flip' END as position,
  COUNT(*), AVG(CASE WHEN pnl > 0 THEN 1.0 ELSE 0.0 END) as win_rate
FROM trade_journal WHERE exit_price IS NOT NULL
GROUP BY position;

-- Pin reliability
SELECT
  COUNT(*) FILTER (WHERE nearest_pin_strength > 70) as strong_pin_entries,
  AVG(CASE WHEN pnl > 0 AND nearest_pin_strength > 70 THEN 1.0 ELSE 0.0 END) as win_rate_at_strong_pin
FROM trade_journal WHERE exit_price IS NOT NULL;

-- Delta pressure alignment
SELECT
  CASE WHEN (direction = 'long' AND delta_pressure_direction = 'bullish')
            OR (direction = 'short' AND delta_pressure_direction = 'bearish')
       THEN 'aligned' ELSE 'misaligned' END as alignment,
  COUNT(*), AVG(CASE WHEN pnl > 0 THEN 1.0 ELSE 0.0 END) as win_rate
FROM trade_journal WHERE exit_price IS NOT NULL
GROUP BY alignment;
```

---

## Internal Architecture Notes

### App Startup Sequence

```python
@app.on_event("startup")
async def startup():
    await redis.connect()          # STATE
    await postgres.connect()       # STATE
    await event_bus.connect()      # STATE
    await alert_manager.start()    # subscribe to all alert channels
    await scheduler.start()        # APScheduler
    # Do NOT trigger chain pulls here — wait for scheduler cron at 09:28
```

### Internal Trigger Endpoints (not exposed to frontend)

```python
# Used by scheduler and WebSocket price threshold handler
POST /internal/trigger-chain-pull/{ticker}
     → triggers DATA router.get_options_chain() → CALC pipeline.run()
     → result written to Redis → gex_updated event fires → WebSocket pushes

# Not in public API — called only by scheduler and ws_monitor event handler
```

---

## Tests You Must Write

```
tests/integration/test_api_gex.py         ← mock Redis, test GET /gex/{ticker}
tests/integration/test_api_journal.py     ← test auto-stamp logic (critical)
tests/integration/test_api_analytics.py   ← mock Postgres, test query filters
tests/integration/test_websocket.py       ← test stream push on gex_updated event
tests/unit/test_alert_manager.py          ← test each alert rule fires correctly
tests/unit/test_scheduler.py             ← freeze time, test cron trigger logic
tests/unit/test_journal_autostamp.py      ← critical: verify all 23+ fields populated

Critical test cases:
- POST /journal with valid GEXState in Redis → all 23+ auto-stamped fields non-null
- POST /journal with NO GEXState in Redis → 503 response
- PUT /journal/{id} → pnl and hold_minutes correctly computed
- GET /analytics?regime=CALM → only CALM trades in result
- WebSocket /ws/stream/SPY: connect → receive current state immediately
- WebSocket /ws/stream/SPY: gex_updated event fires → client receives push within 1s
- Backtest WebSocket: 10x speed → 10-second gap in records sent in 1 second
- Scheduler pre_session_open at 09:28 → macro_calendar_state written to Redis
```
