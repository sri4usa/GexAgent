# CONTEXT SLICE — STATE AGENT
## What this agent needs to know from GEX_Tool_Master_Context_v1.3

---

## Your Domain

You are building the state management layer. Every other agent reads from or writes to infrastructure you own. Redis is the live session memory — if it's wrong, the dashboard shows wrong data. Postgres is the permanent record — if it's missing a field, the analytics and backtesting are broken forever. Your code is the least exciting but the most load-bearing.

You write no business logic. You write no GEX calculations. You are a typed, reliable, observable bridge between the computation layer and the rest of the system.

---

## What You Own

```
backend/state/
├── redis_client.py      ← All Redis reads/writes — typed helpers only
├── postgres_client.py   ← All Postgres reads/writes — asyncpg, append-only
├── event_bus.py         ← Redis pub/sub wrapper — typed publish/subscribe
└── session_manager.py   ← Session clock, poll tier manager
```

No other file in the codebase touches Redis or Postgres directly. If CALC needs to write a GEXState, it calls `redis_client.set_gex_state()`. If API needs to log an alert, it calls `postgres_client.log_alert()`. The state layer is the only place raw Redis/asyncpg calls live.

---

## Section 8 — State Layer Full Specification

### 8.1 Redis — Live Session State

Everything in Redis is ephemeral. It represents "right now." On session close (16:05 EST), the scheduler flushes all live keys. Postgres is the permanent record.

**Full list of keys you manage:**

| Key Pattern | Type | TTL | Purpose |
|---|---|---|---|
| `gex_state:{ticker}` | String (JSON) | 300s | Full GEXState per instrument |
| `chain_cache:{ticker}:{expiry}:{strike}:{type}` | String (JSON) | 600s | Per-contract delta cache |
| `chain_last_pull:{ticker}` | String (JSON) | 600s | Last full chain snapshot |
| `cross_instrument_state` | String (JSON) | 300s | Cross-instrument correlator output |
| `session_context` | String (JSON) | 3600s | Current session + poll tiers |
| `macro_calendar_state` | String (JSON) | 3600s | Next event + proximity label |
| `opex_calendar` | String (JSON) | 86400s | Upcoming expiry dates |
| `risk_free_rate` | String | 86400s | Current 3-month T-bill rate |
| `rate_counter` | Sorted Set | Rolling 60s | Request count for rate limiting |
| `provider_status:{provider}` | String (JSON) | 120s | Health + active status per provider |
| `delta_pressure:{ticker}` | String (JSON) | 86400s | Current delta pressure state |
| `delta_pressure_history:{ticker}` | List | 86400s | Intraday delta pressure log |
| `flip_pressure_current:{ticker}` | String | 300s | LOW/MEDIUM/HIGH label |
| `flip_pressure_log:{ticker}` | List | 1800s | Last 30 undamped flip calcs |
| `alert_queue` | List | 300s | Pending alerts for WebSocket |
| `alert_history` | List | 86400s | Last 200 fired alerts |

### 8.2 Postgres — Historical Log (Append-Only)

**The single most important rule:** Never UPDATE or DELETE a historical record. If a calculation was wrong, log a corrected record alongside the original. The append-only constraint is what makes backtesting and analytics trustworthy.

The one exception: `trade_journal` has an `UPDATE` path for exit price/time only. This is explicitly allowed because trades have two events (entry + exit) that must be linked.

### 8.3 Event Bus — Pub/Sub Channels

You implement the event bus infrastructure. You do not decide what gets published — that is CALC and DATA's responsibility. You provide the typed `publish()` and `subscribe()` methods they call.

```
Channels you must support:
gex_updated:{ticker}            → CALC publishes, WebSocket subscribes
flip_changed:{ticker}           → CALC publishes, Alert Manager subscribes
price_flip_crossed:{ticker}     → CALC publishes, Alert Manager subscribes
regime_changed:{ticker}         → CALC publishes, Greek Dominance calc subscribes
personality_changed:{ticker}    → CALC publishes, Alert Manager subscribes
macro_event_imminent            → API Scheduler publishes, Alert Manager subscribes
macro_event_occurred            → API Scheduler publishes, CALC subscribes
provider_failover               → DATA publishes, API + Postgres logger subscribe
rate_limit_approaching          → DATA publishes, all pollers subscribe
ws_price_threshold:{ticker}     → DATA publishes, DATA chain puller subscribes
pin_break:{ticker}              → CALC publishes, Alert Manager subscribes
put_wall_approach:{ticker}      → CALC publishes, Alert Manager subscribes
gamma_trap:{ticker}             → CALC publishes, Alert Manager subscribes
unusual_oi:{ticker}             → CALC publishes, Alert Manager subscribes
session_transition              → API Scheduler publishes, CALC + DATA subscribe
```

---

## redis_client.py — Full Interface You Must Implement

```python
class GEXRedisClient:

    # ── GEX State ──────────────────────────────────────────────────
    async def set_gex_state(self, ticker: str, state: GEXState) -> None:
        # Serialise with state.model_dump_json()
        # TTL: 300 seconds
        # Key: f"gex_state:{ticker}"

    async def get_gex_state(self, ticker: str) -> Optional[GEXState]:
        # Deserialise with GEXState.model_validate_json(raw)
        # Return None if key missing (do not raise)

    async def get_all_gex_states(self) -> dict[str, GEXState]:
        # Use KEYS "gex_state:*" + MGET
        # Return dict keyed by ticker

    # ── Chain Cache ────────────────────────────────────────────────
    async def set_chain_cache(
        self, ticker: str, expiry: str, strike: float,
        option_type: str, data: dict
    ) -> None:
        # Key: f"chain_cache:{ticker}:{expiry}:{strike}:{option_type}"
        # TTL: 600 seconds

    async def get_chain_cache(self, ticker: str) -> dict[str, dict]:
        # Use SCAN pattern: "chain_cache:{ticker}:*"
        # Return dict keyed by "{expiry}:{strike}:{option_type}"

    async def set_chain_last_pull(self, ticker: str, chain: StandardChain) -> None:
        # Serialise full chain. TTL: 600s

    async def get_chain_last_pull(self, ticker: str) -> Optional[StandardChain]:
        # Used by DATA cache.py for diff computation

    # ── Rate Counter ───────────────────────────────────────────────
    async def increment_rate_counter(self) -> int:
        # Pipeline: ZADD rate_counter {now: uuid}, ZREMRANGEBYSCORE (now-60), ZCARD
        # Returns current count in last 60 seconds

    async def get_rate_count(self) -> int:
        # ZCARD rate_counter (after removing expired)

    # ── Session + Calendar ─────────────────────────────────────────
    async def set_session_context(self, ctx: dict) -> None:
        # TTL: 3600s

    async def get_session_context(self) -> Optional[dict]:
        pass

    async def set_macro_calendar_state(self, state: MacroCalendarState) -> None:
        # TTL: 3600s

    async def get_macro_calendar_state(self) -> Optional[MacroCalendarState]:
        pass

    async def set_risk_free_rate(self, rate: float) -> None:
        # TTL: 86400s

    async def get_risk_free_rate(self) -> Optional[float]:
        pass

    # ── Provider Status ────────────────────────────────────────────
    async def set_provider_status(self, status: ProviderStatus) -> None:
        # Key: f"provider_status:{status.provider.value}"
        # TTL: 120s

    async def get_provider_status(self, provider: Provider) -> Optional[ProviderStatus]:
        pass

    async def get_all_provider_statuses(self) -> dict[str, ProviderStatus]:
        pass

    # ── Delta Pressure ─────────────────────────────────────────────
    async def set_delta_pressure(self, ticker: str, data: dict) -> None:
        # TTL: 86400s (persists full session)

    async def get_delta_pressure(self, ticker: str) -> Optional[dict]:
        pass

    async def append_delta_pressure_history(self, ticker: str, entry: dict) -> None:
        # LPUSH + LTRIM to max 480 entries (8 hours × 60 per hour)
        # TTL: 86400s

    # ── Flip Pressure ──────────────────────────────────────────────
    async def set_flip_pressure_current(self, ticker: str, level: str) -> None:
        # level: "LOW" | "MEDIUM" | "HIGH"
        # Key: f"flip_pressure_current:{ticker}", TTL: 300s

    async def get_flip_pressure_current(self, ticker: str) -> Optional[str]:
        pass

    async def append_flip_pressure_log(self, ticker: str, entry: str) -> None:
        # entry format: "{timestamp}:{undamped_flip_level}"
        # LPUSH + LTRIM to max 30 entries, TTL: 1800s

    async def get_flip_pressure_log(self, ticker: str) -> list[str]:
        # LRANGE 0 29
        pass

    # ── Cross-Instrument ───────────────────────────────────────────
    async def set_cross_instrument_state(self, state: CrossInstrumentState) -> None:
        # TTL: 300s

    async def get_cross_instrument_state(self) -> Optional[CrossInstrumentState]:
        pass

    # ── Alerts ─────────────────────────────────────────────────────
    async def push_alert(self, alert: Alert) -> None:
        # LPUSH to alert_queue (WebSocket consumer BRPOPs this)
        # LPUSH to alert_history + LTRIM to 200, TTL: 86400s

    async def get_recent_alerts(self, n: int = 50) -> list[Alert]:
        # LRANGE alert_history 0 n-1
        pass

    # ── Session Cleanup ────────────────────────────────────────────
    async def flush_session_state(self) -> None:
        # Called at 16:05 EST by scheduler
        # DELETE: gex_state:*, chain_cache:*, chain_last_pull:*
        # DELETE: delta_pressure:*, delta_pressure_history:*
        # DELETE: flip_pressure_current:*, flip_pressure_log:*
        # KEEP: alert_history, provider_status, session_context, macro_calendar_state
        pass
```

---

## postgres_client.py — Full Interface You Must Implement

```python
class GEXPostgresClient:

    # ── GEX Logging ────────────────────────────────────────────────
    async def log_gex_state(self, state: GEXState) -> None:
        # INSERT INTO gex_log — map all GEXState fields to columns
        # Every field in gex_log must be populated — no nulls except macro_event_flag
        # Use executemany if batching

    async def log_flip_pressure(
        self, ticker: str, undamped: float, published: float,
        was_published: bool, pressure: str
    ) -> None:
        # INSERT INTO flip_pressure_log

    # ── Trade Journal ──────────────────────────────────────────────
    async def log_trade_entry(self, entry: TradeJournalEntry) -> int:
        # INSERT INTO trade_journal (all fields except exit_*)
        # RETURNING id — return the new row id

    async def update_trade_exit(
        self, trade_id: int, exit_price: float, exit_at: datetime
    ) -> None:
        # UPDATE trade_journal SET exit_price=?, exit_at=?, pnl=?, hold_minutes=?
        # WHERE id=?
        # This is the ONE allowed UPDATE in the entire schema

    # ── Alerts + Events ────────────────────────────────────────────
    async def log_alert(self, alert: Alert) -> None:
        # INSERT INTO alert_history

    async def log_provider_event(
        self, event_type: str, from_p: Optional[str],
        to_p: Optional[str], reason: str, rate: int
    ) -> None:
        # INSERT INTO provider_event_log

    # ── Analytics Queries (read-only) ──────────────────────────────
    async def get_gex_history(
        self, ticker: str, from_dt: datetime, to_dt: datetime
    ) -> list[dict]:
        # SELECT * FROM gex_log WHERE ticker=? AND recorded_at BETWEEN ? AND ?
        # ORDER BY recorded_at ASC

    async def get_journal_entries(self, filters: dict) -> list[dict]:
        # SELECT * FROM trade_journal WHERE filters apply
        # Supports: ticker, session_label, vol_regime, market_personality,
        #           calculation_mode, from_dt, to_dt, min_pnl, max_pnl

    async def get_journal_stats(self, filters: dict) -> dict:
        # Aggregate query:
        # COUNT(*) as total, SUM(pnl) as total_pnl, AVG(pnl) as avg_pnl,
        # COUNT(*) FILTER (WHERE pnl > 0) / COUNT(*) as win_rate
        # GROUP BY vol_regime, market_personality, session_label, calculation_mode

    async def get_backtest_sessions(
        self, ticker: str, date: str
    ) -> list[dict]:
        # SELECT * FROM gex_log WHERE ticker=? AND DATE(recorded_at)=?
        # ORDER BY recorded_at ASC
        # Used by backtest replay API endpoint

    async def log_session_summary(self, summary: dict) -> None:
        # INSERT INTO session_log

    # ── Connection Management ──────────────────────────────────────
    async def connect(self) -> None:
        # asyncpg.create_pool(dsn=settings.POSTGRES_DSN, min_size=2, max_size=10)

    async def close(self) -> None:
        # await pool.close()
```

---

## event_bus.py — Full Interface You Must Implement

```python
class GEXEventBus:

    async def publish(self, channel: str, event: BaseModel) -> None:
        # await redis.publish(channel, event.model_dump_json())

    async def subscribe(self, channel: str, handler: Callable) -> None:
        # Create pubsub, psubscribe to channel
        # Run handler(event_data: dict) in background task on each message
        # handler receives parsed dict — caller deserialises to specific event type

    async def subscribe_pattern(self, pattern: str, handler: Callable) -> None:
        # e.g. subscribe_pattern("gex_updated:*", handler)
        # handler receives (channel: str, event_data: dict)

    async def unsubscribe(self, channel: str) -> None:
        pass
```

**Important:** event_bus uses a separate Redis connection from redis_client. Do not share the same connection object — pub/sub blocks the connection.

---

## session_manager.py — Session Clock

```python
# Session boundaries (US Eastern Time)
SESSIONS = {
    "pre_market":  (time(0, 0),   time(9, 30)),
    "morning":     (time(9, 30),  time(10, 30)),
    "mid":         (time(10, 30), time(15, 0)),
    "power_hour":  (time(15, 0),  time(16, 0)),
    "after_hours": (time(16, 0),  time(23, 59)),
}

class SessionManager:

    def get_current_session(self) -> Session:
        # Use US/Eastern timezone. Return Session enum value.

    def get_poll_tiers(self, session: Session) -> dict[str, int]:
        # Return {ticker: interval_seconds} for current session
        # From POLL_TIERS in PROMPT_DATA.md

    def minutes_to_next_session(self) -> int:
        pass

    async def on_session_transition(
        self, from_session: Session, to_session: Session
    ) -> None:
        # 1. Update session_context in Redis
        # 2. Publish SessionTransitionEvent with new poll tiers
        # 3. Log to session_log in Postgres
```

---

## Postgres Schema — Key Tables You Must Know

Full DDL is in `schemas/postgres_schema.sql`. The tables you write to:

| Table | Written By | Key Columns |
|---|---|---|
| `gex_log` | `log_gex_state()` | All GEXState fields — 35+ columns |
| `flip_pressure_log` | `log_flip_pressure()` | ticker, undamped_flip, published_flip, was_published |
| `trade_journal` | `log_trade_entry()` + `update_trade_exit()` | 40+ auto-stamped fields + exit fields |
| `alert_history` | `log_alert()` | alert_type, color, priority, message, context (JSONB) |
| `provider_event_log` | `log_provider_event()` | event_type, from/to provider, reason, rate |
| `session_log` | `log_session_summary()` | date, ticker, opened/closed above flip, dominant regime |
| `backtest_gex_log` | BacktestBuilder (separate service) | Same as gex_log + backtest_run_id |

**Every INSERT must succeed or raise — never silently swallow Postgres errors.** Use `asyncpg`'s exception types and let them bubble to the caller (pipeline.py or API layer), which decides whether to retry or alert.

---

## Settings You Need

```python
# backend/config/settings.py (you read from here, you don't write it)
class Settings(BaseSettings):
    REDIS_URL: str = "redis://localhost:6379/0"
    REDIS_PUBSUB_URL: str = "redis://localhost:6379/1"  # separate DB for pub/sub
    POSTGRES_DSN: str = "postgresql://gex:gex@localhost:5432/gex"
    REDIS_MAX_CONNECTIONS: int = 20
    POSTGRES_POOL_MIN: int = 2
    POSTGRES_POOL_MAX: int = 10
```

---

## Tests You Must Write

```
tests/unit/test_redis_client.py     ← use fakeredis, mock all Redis calls
tests/unit/test_postgres_client.py  ← use asyncpg mock or test Postgres DB
tests/unit/test_event_bus.py        ← use fakeredis pub/sub
tests/unit/test_session_manager.py  ← freeze time, verify session transitions

Critical test cases:
- set_gex_state() then get_gex_state() → exact round-trip, no field loss
- log_gex_state() → verify all 35+ columns present in INSERT (not just a few)
- get_journal_stats() with filters → verify win_rate calculation is correct
- flush_session_state() → verify gex_state:* deleted, alert_history NOT deleted
- rate_counter at t=0, t=30, t=61 → verify old entries expire from sorted set
- append_flip_pressure_log() × 35 → verify LTRIM keeps only 30
- Event bus: publish on channel → subscribed handler fires with correct payload
- Session transition at 09:30 EST → verify session_context updated in Redis
```

---

## What Other Agents Depend On You For

| Agent | Depends On |
|---|---|
| CALC (pipeline.py) | `redis_client.set_gex_state()`, `postgres_client.log_gex_state()`, `event_bus.publish()` |
| DATA (router.py) | `redis_client.increment_rate_counter()`, `redis_client.set_provider_status()`, `event_bus.publish()` |
| DATA (cache.py) | `redis_client.set_chain_cache()`, `redis_client.get_chain_cache()`, `redis_client.get_chain_last_pull()` |
| API (all routes) | `redis_client.get_gex_state()`, `postgres_client.get_journal_entries()`, etc. |
| API (scheduler) | `redis_client.set_session_context()`, `redis_client.set_macro_calendar_state()` |
| API (websockets) | `redis_client.get_recent_alerts()`, `event_bus.subscribe()` |

You are the dependency for every other agent. Build STATE first. Nothing else can be fully tested until you are done.
