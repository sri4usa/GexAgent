# Module Handoff Template

Use this template when passing a completed module from one agent to the next.
Copy and paste into the receiving agent's session as the first message.

---

```
HANDOFF: {module_name}
FROM: {source_agent}  →  TO: {receiving_agent}
DATE: {date}

═══════════════════════════════════════════
MODULE: backend/{path}/{filename}.py
STATUS: COMPLETE + TESTED
═══════════════════════════════════════════

WHAT THIS MODULE DOES:
{one sentence description}

FUNCTION SIGNATURES:
{list each public function/class with its signature and brief description}
e.g.:
  async def get_options_chain(ticker: str, expiry: Optional[str]) → StandardChain
  async def get_quote(ticker: str) → StandardQuote

INPUT TYPES (all from schemas/data_contracts.py):
  - {TypeName}: used as {input/parameter}
  - ...

OUTPUT TYPES (all from schemas/data_contracts.py):
  - {TypeName}: returned by {function}
  - ...

REDIS KEYS WRITTEN (if any):
  - {key_format}: written by {function}, TTL {n} seconds
  - ...

REDIS KEYS READ (if any):
  - {key_format}: read by {function}
  - ...

EVENTS PUBLISHED (if any):
  - {EventType} on channel {channel}: triggered by {condition}
  - ...

EVENTS CONSUMED (if any):
  - {EventType} on channel {channel}: handled by {handler}
  - ...

KNOWN LIMITATIONS / ASSUMPTIONS:
  - {anything the receiving agent needs to know about edge cases}
  - {e.g.: "Schwab chain response has nulls for OI on 0DTE at open — handled by returning 0"}

TESTS:
  - {test file path} — {n} tests, all passing
  - Test fixtures: {list any fixture files created}

HOW TO IMPORT:
  from {module_path} import {ClassName or function_name}
  e.g.: from providers.router import ProviderRouter

WHAT THE RECEIVING AGENT NEEDS TO DO:
  1. {specific step}
  2. {specific step}
  3. ...
```

---

## Example Completed Handoff

```
HANDOFF: redis_client.py
FROM: STATE agent  →  TO: CALC agent (pipeline.py) + DATA agent (router.py)
DATE: 2025-01-20

═══════════════════════════════════════════
MODULE: backend/state/redis_client.py
STATUS: COMPLETE + TESTED
═══════════════════════════════════════════

WHAT THIS MODULE DOES:
Typed async Redis client wrapper — all Redis reads/writes for the GEX Tool go through this class.

FUNCTION SIGNATURES:
  async def set_gex_state(ticker: str, state: GEXState) → None
  async def get_gex_state(ticker: str) → Optional[GEXState]
  async def get_all_gex_states() → dict[str, GEXState]
  async def set_chain_cache(ticker, expiry, strike, option_type, data) → None
  async def get_chain_diff(ticker, new_chain: StandardChain) → list[str]
  async def increment_rate_counter() → int
  async def push_alert(alert: Alert) → None
  async def get_recent_alerts(n: int = 50) → list[Alert]
  async def set_session_context(ctx: dict) → None
  async def get_session_context() → dict
  async def set_macro_calendar_state(state: MacroCalendarState) → None
  async def get_macro_calendar_state() → MacroCalendarState
  async def set_delta_pressure(ticker: str, data: dict) → None
  async def get_delta_pressure(ticker: str) → Optional[dict]
  async def set_cross_instrument_state(state: CrossInstrumentState) → None
  async def get_cross_instrument_state() → Optional[CrossInstrumentState]

INPUT TYPES: GEXState, StandardChain, Alert, MacroCalendarState, CrossInstrumentState
OUTPUT TYPES: GEXState, Optional[GEXState], dict, list[Alert], int

REDIS KEYS WRITTEN:
  - gex_state:{ticker}: TTL 300s
  - chain_cache:{ticker}:{expiry}:{strike}:{type}: TTL 600s
  - rate_counter (sorted set): rolling 60s window
  - alert_queue (list): TTL 300s
  - session_context: TTL 3600s
  - macro_calendar_state: TTL 3600s

KNOWN LIMITATIONS:
  - Redis connection uses a module-level singleton (redis = GEXRedisClient())
  - On connection failure: raises RedisConnectionError (do not catch — let it bubble)
  - chain_diff compares iv, gamma, oi, volume only — ignores bid/ask changes

TESTS:
  - tests/unit/test_redis_client.py — 22 tests, all passing
  - Uses fakeredis for all tests — no running Redis needed

HOW TO IMPORT:
  from state.redis_client import redis  (singleton instance)

WHAT THE RECEIVING AGENT NEEDS TO DO:
  1. Import: from state.redis_client import redis
  2. In pipeline.py final step: await redis.set_gex_state(ticker, state)
  3. In router.py: await redis.increment_rate_counter() before each API call
  4. Do NOT instantiate GEXRedisClient directly — use the singleton
```
