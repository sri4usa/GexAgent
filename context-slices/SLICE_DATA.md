# CONTEXT SLICE — DATA AGENT
## What this agent needs to know from GEX_Tool_Master_Context_v1.3

---

## Your Domain

You are building the data ingestion layer. Your job is to get raw data from brokerages and normalise it into clean, typed models that the computation layer can consume. You are the only layer that knows about Schwab, IBKR, Tradier, or Polygon. Everyone else sees only `StandardChain`, `StandardOHLCV`, `StandardQuote`.

You also own the rate-limit budget. If you burn the Schwab limit, the whole tool goes dark. That is your responsibility, not the API layer's.

---

## Section 1 — Instruments You Must Support

| Ticker | Type | Notes |
|---|---|---|
| SPY | ETF Options | American-style, dividend-adjusted |
| SPX | Index Options | AM-settled — 3rd Friday monthly ONLY. Stops trading Thursday close, settles Friday morning open (SOQ price). |
| SPXW | Index Options | PM-settled — every other weekday expiry including all daily 0DTE. Settles 4:00pm. This is what traders mean by "0DTE SPX". |
| QQQ | ETF Options | Tech-driven |
| IWM | ETF Options | Macro-driven, cleaner signal |

**The SPX vs SPXW distinction is set by YOU in the normalisation step, not by the computation layer.** When parsing a chain response:
- If ticker is `SPX` AND expiry is the 3rd Friday of the current month → `is_spxw = False`, `is_0dte` depends on date
- All other SPX-family contracts (daily, weekly, non-3rd-Friday monthly) → `is_spxw = True`
- On 3rd Friday morning: SPX AM contracts are already settled — they will appear in the chain with zero bid/ask. Set a flag or exclude them. The CALC engine's Mode C layer must never receive them.

---

## Section 6 — Provider Architecture

### Priority Order
```
Primary:    Schwab API          (free with brokerage account)
Fallback 1: IBKR TWS API        (free with brokerage account, via ib_insync)
Fallback 2: Tradier Pro         ($10/month)
Historical: Polygon.io          (backtest only, $79+/month)
Validation: ORATS near-EOD      ($599 one-time — not your concern, read-only reference)
```

### When to Failover
```python
CIRCUIT_BREAKER_THRESHOLD = 3   # consecutive failures
CIRCUIT_RESET_SECONDS = 300     # 5 min before retrying failed provider

# Failover triggers:
# - 3 consecutive timeouts
# - HTTP 429 (rate limit hit — should not happen if budget managed correctly)
# - HTTP 5xx
# - Connection refused (IBKR TWS not running)

# On failover:
# 1. Switch active provider
# 2. Write to Redis: provider_status:{provider}
# 3. Publish ProviderFailoverEvent on event bus
# 4. Log to provider_event_log in Postgres
# 5. Alert Manager fires YELLOW "Provider Failover" alert
```

---

## Section 6.1 — Schwab API (Primary)

### Confirmed Capabilities
| Data | Available | Notes |
|---|---|---|
| Full options chain | YES | Strike, expiry, OI, volume, bid/ask, delta, gamma, theta, vega, IV |
| WebSocket Level 1 | YES | Best bid/ask/last/volume — aggregated, not per-trade |
| Intraday OHLCV bars | YES | Up to 6 months intraday history |
| Greeks per contract | YES | Delivered as part of chain response |
| Tick-by-tick options | NO | Level 1 aggregated only |
| Rate limit | ~120 req/min | Max 300 symbols across all connections |

### Endpoints
```
Base URL: https://api.schwabapi.com/marketdata/v1

Chain:    GET /chains
          ?symbol={ticker}
          &includeUnderlyingQuote=true
          &range=ALL              # ITM + OTM
          &strikeCount=50         # 50 strikes each side of ATM (configurable)

Bars:     GET /pricehistory
          ?symbol={ticker}
          &periodType=day
          &period=1
          &frequencyType=minute
          &frequency=5

Quote:    GET /quotes/{ticker}

Streaming: wss://streamer.schwab.com
           SUBS service: LEVELONE_OPTIONS for options Level 1
           SUBS service: LEVELONE_EQUITIES for underlying
```

### Auth
```python
# OAuth 2.0 — PKCE flow
# Tokens stored in Redis:
#   schwab_access_token   (TTL: 30 min)
#   schwab_refresh_token  (TTL: 7 days)
# Proactively refresh access token at TTL - 5 min
# If refresh fails: failover to IBKR immediately, do not retry Schwab until reset
```

### Schwab Chain Response — Key Fields to Extract
```python
# Response structure (simplified):
{
  "underlyingPrice": 590.75,
  "callExpDateMap": {
    "2025-01-15:0": {          # expiry:DTE
      "590.0": [{              # strike
        "bid": 1.23,
        "ask": 1.25,
        "last": 1.24,
        "totalVolume": 4521,
        "openInterest": 12450,
        "volatility": 18.2,    # IV as percentage (divide by 100)
        "delta": 0.48,
        "gamma": 0.082,
        "theta": -0.034,
        "vega": 0.21,
        "daysToExpiration": 0,
        "expirationDate": "2025-01-15T20:15:00Z",
        "settlementType": "P"  # "P" = PM, "A" = AM — use this for is_spxw
      }]
    }
  },
  "putExpDateMap": { ... same structure ... }
}
```

**Critical:** `settlementType: "P"` = PM-settled (SPXW). `"A"` = AM-settled (SPX 3rd Friday). Use this field directly — do not compute it from dates.

### Schwab WebSocket — Level 1 Streaming
```python
# Subscribe to underlying price updates:
# Service: LEVELONE_EQUITIES
# Fields: 1 (bid), 2 (ask), 3 (last), 8 (volume), 31 (mark)

# On price update event:
# 1. Check if abs(new_price - last_price) / last_price > PRICE_THRESHOLD (0.001)
# 2. If yes: publish WebSocketPriceThresholdEvent → triggers immediate chain pull
# 3. Update last_price in memory
# 4. The WebSocket itself does NOT count toward the 120 req/min budget
```

---

## Section 6.2 — IBKR TWS API (Fallback 1)

### Confirmed Capabilities
| Data | Available | Notes |
|---|---|---|
| Options chain + greeks | YES | Tick types 10/11/12/13 return delta, gamma, vega, theta, IV |
| RTVolume (tick type 233) | YES | Last price + size + timestamp per underlying trade |
| 5-second real-time bars | YES | OHLCV bars updated every 5 seconds |
| Historical tick data (options) | YES | Historical only — not real-time |
| Tick-by-tick options (real-time) | NO | Explicitly not available for options real-time |
| Default streaming lines | 100 simultaneous | Expandable via quote booster packs |

### Connection
```python
# Library: ib_insync
# pip install ib_insync

from ib_insync import IB, Option, Stock

ib = IB()
await ib.connectAsync('127.0.0.1', 7497, clientId=1)  # TWS must be running

# Chain request pattern:
underlying = Stock('SPY', 'SMART', 'USD')
chains = await ib.reqSecDefOptParamsAsync(
    underlying.symbol, '', underlying.secType, underlying.conId
)
# Then reqMktData() for each strike with tick types "10,11,12,13,100,101,104,106"
# Tick type 13 = model greeks (includes IV, delta, gamma, vega, theta)
```

### IBKR Normalisation Note
IBKR returns greeks with different sign conventions from Schwab. Normalise:
- Theta: IBKR returns negative for long options — matches convention, no change needed
- Delta for puts: IBKR returns negative — matches convention
- Gamma: always positive from IBKR — matches convention

### IBKR Rate Considerations
- 100 simultaneous market data lines = effectively 100 option contracts streaming at once
- For full chain (50+ strikes × 2 sides × multiple expiries): use snapshot requests, not streaming
- `reqMktDataAsync()` with `snapshot=True` — returns current data without subscribing
- Each snapshot counts toward pacing limit (50 requests per 0.1 second — IBKR's internal limit)

---

## Section 6.3 — Tradier Pro (Fallback 2)

### Key Difference From Schwab/IBKR
- Tradier includes ORATS greeks in the chain response — these are high-quality vendor greeks
- **Do NOT use Tradier greeks as primary for GEX computation** — still use BS-computed greeks
- Log Tradier greeks as `vendor_gamma`, `vendor_iv` on the `RawOptionContract` for validation only

### Endpoint
```
GET https://api.tradier.com/v1/markets/options/chains
    ?symbol={ticker}&expiration={YYYY-MM-DD}&greeks=true
Authorization: Bearer {API_KEY}
```

---

## Section 6.4 — Rate-Limit Budget Architecture (Critical)

### Budget Tracking
```python
# Redis sorted set: rate_counter
# Every outbound API request:
async def track_request(self) -> int:
    now = time.time()
    pipe = redis.pipeline()
    pipe.zadd("rate_counter", {str(uuid4()): now})
    pipe.zremrangebyscore("rate_counter", 0, now - 60)
    pipe.zcard("rate_counter")
    _, _, count = await pipe.execute()
    if count > 100:
        await event_bus.publish("rate_limit_approaching",
            RateLimitApproachingEvent(current_rate=count, threshold=100, ...))
    return count

# NEVER make a request without calling track_request() first
# If count > 110: return cached data, log RATE_LIMIT_CRITICAL
```

### Tiered Polling System
```python
# Poll interval in seconds per ticker per session
POLL_TIERS = {
    "pre_market":  {"SPX": 300, "SPXW": 300, "SPY": 300, "QQQ": 300, "IWM": 300},
    "morning":     {"SPX":  60, "SPXW":  60, "SPY":  60, "QQQ":  60, "IWM": 180},
    "mid":         {"SPX":  60, "SPXW":  60, "SPY":  60, "QQQ":  60, "IWM": 300},
    "power_hour":  {"SPX":  60, "SPXW":  30, "SPY":  60, "QQQ":  60, "IWM": 300},
    "after_hours": None,  # stop all polling
}
# SPXW at 30s during power hour = highest priority (0DTE gamma changes fastest)
# IWM always slowest — less intraday flow, model validation only

# On RateLimitApproachingEvent:
# Downgrade all Tier 2 (60s) instruments to Tier 3 (180s) immediately
# Log RATE_LIMIT_APPROACHING event in provider_event_log
```

### WebSocket as Pull Trigger
```python
# Schwab Level 1 WebSocket fires on every quote update (0 API cost)
# Use it as a trigger, not for data:

class WebSocketPriceMonitor:
    PRICE_THRESHOLD_PCT = 0.001  # 0.1%

    async def on_underlying_update(self, ticker: str, new_price: float):
        old_price = self.last_prices.get(ticker)
        if old_price and abs(new_price - old_price) / old_price > self.PRICE_THRESHOLD_PCT:
            # Bypass tier timer — trigger immediate chain pull
            await event_bus.publish(
                f"ws_price_threshold:{ticker}",
                WebSocketPriceThresholdEvent(
                    ticker=ticker,
                    old_price=old_price,
                    new_price=new_price,
                    move_pct=(new_price - old_price) / old_price,
                    fired_at=datetime.utcnow()
                )
            )
            self.tier_timers[ticker].reset()  # reset the normal poll timer
        self.last_prices[ticker] = new_price
```

### Budget Maths (steady-state, know these numbers)
```
4 index instruments at 60s = 4 req/min
SPXW at 30s (power hour only) = 2 req/min (replaces the 60s SPXW slot)
Provider health checks = 3 req/min (one per provider)
WebSocket = 0 req/min

Total steady-state: ~7 req/min
With MAG7 at 300s: +7×0.2 = 1.4 req/min → ~8.4 req/min total
Safety margin: >90% below the 120 req/min Schwab limit
```

---

## Section 7 — Delta-Update Cache (cache.py)

The chain rarely changes completely between polls. Only ATM and near-ATM contracts move meaningfully. The cache stores last known state and computes a diff — CALC engine only processes changed contracts.

```python
# Cache key per contract:
# chain_cache:{ticker}:{expiry}:{strike}:{call|put}
# Value: {iv, delta, gamma, vanna, charm, oi, volume, last_updated}

# On each chain pull:
async def process_chain_pull(self, ticker: str, chain: StandardChain):
    cached = await redis.get_chain_cache(ticker)  # all cached contracts
    changed = []

    for contract in chain.contracts:
        cache_key = f"{contract.expiry}:{contract.strike}:{contract.option_type}"
        cached_contract = cached.get(cache_key)

        if cached_contract is None:
            changed.append(contract)  # new contract
        elif self._is_changed(contract, cached_contract):
            changed.append(contract)  # changed contract

        # Update cache for this contract
        await redis.set_chain_cache(
            ticker, contract.expiry, contract.strike,
            contract.option_type.value,
            {"iv": contract.iv, "delta": contract.delta,
             "gamma": contract.gamma, "oi": contract.open_interest,
             "volume": contract.volume, "last_updated": datetime.utcnow().isoformat()}
        )

    # Return full chain (for CALC to have complete context) + changed list
    return chain, changed

def _is_changed(self, new: RawOptionContract, cached: dict) -> bool:
    # Compare fields that affect GEX calculation:
    return (
        abs(new.open_interest - cached["oi"]) > 0 or
        abs(new.volume - cached["volume"]) > 0 or
        (new.iv is not None and abs(new.iv - cached.get("iv", 0)) > 0.001)
    )
    # Do NOT flag changed for bid/ask drift alone — irrelevant to GEX
```

---

## What You Hand Off to CALC (pipeline.py)

Your router returns a `StandardChain`. The pipeline calls:
```python
chain = await router.get_options_chain("SPY")
# chain.contracts are RawOptionContract objects
# All have is_spxw and is_0dte set correctly
# All have open_interest from prior OCC OI (not intraday)
# Greek fields (iv, delta, gamma) are from vendor — CALC will recompute with BS
```

CALC's `greeks.py` takes the `StandardChain` and computes all greeks from scratch using Black-Scholes. Vendor greeks on `RawOptionContract` are stored for comparison/validation but never used in GEX calculation.

---

## What You Log to Redis / Postgres

### Redis (your writes)
```
chain_cache:{ticker}:{expiry}:{strike}:{type}  → per-contract cache
chain_last_pull:{ticker}                        → full chain snapshot for diff
rate_counter                                    → rolling 60s request counter
provider_status:{provider}                      → health + active status
```

### Postgres (via postgres_client)
```
provider_event_log  → every failover, rate limit event, health check failure
```

### Events You Publish
```
provider_failover           → when switching active provider
rate_limit_approaching      → when 60s count > 100
ws_price_threshold:{ticker} → when underlying moves > 0.1%
```

---

## Error Handling Patterns

```python
# Every provider call:
try:
    result = await provider.get_options_chain(ticker)
    await self.reset_failure_count(provider)
    return result
except asyncio.TimeoutError:
    await self.increment_failure_count(provider)
    if self.failure_count[provider] >= CIRCUIT_BREAKER_THRESHOLD:
        await self.failover()
    raise DataProviderError(f"{provider} timeout")
except Exception as e:
    logger.error(f"Provider {provider} error: {e}", exc_info=True)
    await self.increment_failure_count(provider)
    raise

# Never return stale data as fresh. If all providers fail:
# Return the last cached chain from Redis + set a STALE flag on it
# CALC will reduce confidence tier when it sees STALE flag
```

---

## Tests You Must Write

```
tests/integration/test_schwab.py    — mock HTTP responses, verify normalisation
tests/integration/test_ibkr.py      — mock ib_insync, verify normalisation
tests/unit/test_router.py           — mock all providers, test failover logic
tests/unit/test_cache.py            — verify diff logic with fixture chains
tests/unit/test_ws_monitor.py       — verify threshold trigger fires correctly
tests/fixtures/sample_chain_spy.json   — realistic SPY chain snapshot
tests/fixtures/sample_chain_spx.json   — SPX chain with AM + SPXW contracts mixed
```

### Critical Test Cases
- SPX 3rd Friday chain: verify AM contracts get `is_spxw=False`, SPXW contracts get `is_spxw=True`
- Rate counter at 101: verify `RateLimitApproachingEvent` fires AND cached data is returned
- Failover: after 3 consecutive Schwab failures, verify router switches to IBKR and fires `ProviderFailoverEvent`
- Cache diff: chain with 50 contracts where only 3 changed → verify only 3 returned in changed list
- WebSocket threshold: price moves 0.05% → no event. Price moves 0.15% → event fires.
