# GEX Tool — Redis Schema
## Every key, type, TTL, and who reads/writes it

All keys use the prefix pattern `{namespace}:{identifier}`.
All JSON values store Pydantic model dicts (serialised with `.model_dump()`).

---

## Live GEX State

| Key | Type | TTL | Writer | Readers |
|---|---|---|---|---|
| `gex_state:{ticker}` | JSON string | 5 min | CALC (GEX Engine) | API, WebSocket, FRONT |
| `chain_cache:{ticker}:{expiry}:{strike}:{type}` | JSON string | 10 min | DATA | CALC |
| `cross_instrument_state` | JSON string | 5 min | CALC (Correlator) | API, FRONT |
| `session_context` | JSON string | 1 hour | API (Scheduler) | All |

### `gex_state:{ticker}` payload
```json
{
  "ticker": "SPY",
  "spot": 590.75,
  "computed_at": "2025-01-15T14:32:00Z",
  "session": "mid",
  "mode": "B",
  "provider": "schwab",
  "net_gex": 2450000000,
  "normalized_gex_score": 1.24,
  "flip_levels": { ... FlipLevels ... },
  "key_levels": { ... KeyLevels ... },
  "level_ladder": [ ... list[LevelItem] ... ],
  "vol_regime": "CALM",
  "regime_confidence": "HIGH",
  "greek_dominance": {"gamma": 0.78, "vanna": 0.15, "charm": 0.07},
  "market_personality": "GAMMA_MAGNET",
  "vanna_gex_ratio": 0.14,
  "put_call_skew_pct": 1.8,
  "skew_regime": "HIGH_NORMAL",
  "rv_iv_spread": 2.3,
  "delta_pressure_score": 0.45,
  "delta_pressure_direction": "bullish",
  "flip_pressure": "LOW",
  "level_confidence": "HIGH",
  "macro_event_flag": null,
  "opex_days": 3,
  "opex_week": true,
  "was_published": true
}
```

---

## Chain Cache (Delta-Update System)

| Key | Type | TTL | Writer | Readers |
|---|---|---|---|---|
| `chain_cache:{ticker}:{expiry}:{strike}:{call\|put}` | JSON string | 10 min | DATA | CALC |
| `chain_last_pull:{ticker}` | JSON string | 10 min | DATA | DATA (for diff) |
| `rate_counter` | Sorted set | Rolling 60s | DATA | DATA |

### `chain_cache` value
```json
{
  "iv": 0.182,
  "delta": -0.34,
  "gamma": 0.012,
  "vanna": -0.003,
  "charm": -0.001,
  "oi": 4500,
  "volume": 1240,
  "last_updated": "2025-01-15T14:32:00Z"
}
```

---

## Rate Limit Tracking

```
ZADD rate_counter {unix_timestamp} {request_id}
ZREMRANGEBYSCORE rate_counter 0 {now - 60}
ZCARD rate_counter  → current request count in last 60 seconds
```

If ZCARD > 100: publish RATE_LIMIT_APPROACHING event to event bus, downgrade Tier 2 → Tier 3.

---

## Flip Pressure Log

| Key | Type | TTL | Writer | Readers |
|---|---|---|---|---|
| `flip_pressure_log:{ticker}` | List (LPUSH) | 30 min | CALC | CALC, API |
| `flip_pressure_current:{ticker}` | String | 5 min | CALC | API, WebSocket |

Each list entry: `"{timestamp}:{undamped_flip_level}"`
Max list length: 30 entries (LTRIM after each LPUSH)

---

## Session & Calendar State

| Key | Type | TTL | Writer | Readers |
|---|---|---|---|---|
| `session_context` | JSON string | 1 hour | API Scheduler | All |
| `macro_calendar_state` | JSON string | 1 hour | API Scheduler | CALC (Confidence), API, FRONT |
| `opex_calendar` | JSON string | 24 hours | API Scheduler | API, FRONT |
| `risk_free_rate` | String | 24 hours | API Scheduler | CALC |

### `session_context` payload
```json
{
  "current_session": "mid",
  "session_start": "2025-01-15T10:30:00Z",
  "next_session": "power_hour",
  "next_session_start": "2025-01-15T15:00:00Z",
  "minutes_to_next": 87,
  "poll_tiers": {
    "SPX_0DTE": 2,
    "SPY": 2,
    "SPX": 2,
    "QQQ": 2,
    "IWM": 3
  }
}
```

---

## Delta Pressure Accumulator

| Key | Type | TTL | Writer | Readers |
|---|---|---|---|---|
| `delta_pressure:{ticker}` | JSON string | 1 day | CALC | API, WebSocket |
| `delta_pressure_history:{ticker}` | List | 1 day | CALC | API (backtest) |

### `delta_pressure` payload
```json
{
  "score": 0.45,
  "direction": "bullish",
  "cumulative_sum": 1240000,
  "last_updated": "2025-01-15T14:32:00Z",
  "session_start_value": 0
}
```

---

## Alert Queue

| Key | Type | TTL | Writer | Readers |
|---|---|---|---|---|
| `alert_queue` | List (LPUSH) | 5 min | CALC, API Scheduler | WebSocket (BRPOP) |
| `alert_history` | List | 1 day | WebSocket consumer | API |

Each alert: JSON-serialised `Alert` model (see data_contracts.py)
Max alert_history length: 200 (LTRIM after each LPUSH)

---

## Provider Status

| Key | Type | TTL | Writer | Readers |
|---|---|---|---|---|
| `provider_status:{provider}` | JSON string | 2 min | API Scheduler | DATA (ProviderRouter), API |

---

## Pub/Sub Channels

| Channel | Publisher | Subscribers | Payload |
|---|---|---|---|
| `gex_updated:{ticker}` | CALC | WebSocket broadcaster | `{"ticker": "SPY", "state_key": "gex_state:SPY"}` |
| `flip_changed:{ticker}` | CALC | Alert Manager, WebSocket | `{"ticker", "old_flip", "new_flip", "direction"}` |
| `regime_changed:{ticker}` | CALC | Greek Dominance calculator, API | `{"ticker", "old_regime", "new_regime"}` |
| `alert_fired` | Alert Manager | WebSocket | Alert JSON |
| `provider_failover` | DATA ProviderRouter | Logger, API | `{"from": "schwab", "to": "ibkr", "reason": "..."}` |
| `rate_limit_approaching` | DATA | All pollers | `{"current_rate": 102, "threshold": 100}` |

---

## Notes

- All TTLs are guidelines. Keys without TTL must be explicitly deleted at session close.
- Never write to a key owned by another agent without going through the event bus.
- On session close (16:00 EST): flush all `gex_state:*`, `chain_cache:*`, `delta_pressure:*`, `flip_pressure_*` keys.
- `chain_cache` is the only key where DATA agent writes and CALC agent reads directly without pub/sub.
