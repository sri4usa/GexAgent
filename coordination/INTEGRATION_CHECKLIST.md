# Integration Checklist

Run these checks when wiring two modules together for the first time.
Do all checks in ARCH session (Claude Projects with master context).

---

## Checklist 1: STATE ready for DATA + CALC

Run when `redis_client.py` and `postgres_client.py` are complete.

- [ ] `from state.redis_client import redis` works in both `providers/router.py` and `engines/pipeline.py`
- [ ] `redis.set_gex_state("SPY", mock_state)` writes a valid key with correct TTL
- [ ] `redis.get_gex_state("SPY")` returns the same GEXState object (serialisation round-trip)
- [ ] `redis.get_chain_diff()` correctly identifies changed contracts in a mock diff scenario
- [ ] `redis.increment_rate_counter()` returns increasing count; resets after 60 seconds
- [ ] `postgres.log_gex_state(mock_state)` inserts a row in `gex_log` with all fields
- [ ] `event_bus.publish("gex_updated:SPY", event)` delivers to a subscribed handler

---

## Checklist 2: DATA → CALC (first live chain pull)

Run when `router.py` and `greeks.py` are complete.

- [ ] `router.get_options_chain("SPY")` returns a valid `StandardChain`
- [ ] All contracts have `is_spxw` and `is_0dte` set correctly
- [ ] On a Friday with SPX chain: verify SPX AM contracts have `is_spxw=False`, SPXW have `is_spxw=True`
- [ ] `greeks.enrich_chain(chain, spot, risk_free)` returns `EnrichedChain` with no None values for iv_computed, gamma, vanna, charm
- [ ] Validate at least one IV: take a contract with known mid price, verify `iv_computed` is within 0.5% of a reference IV calculator
- [ ] `gex.compute_gex(enriched_chain, mode=A)` returns `GEXBarChart` with at least 20 strikes populated
- [ ] Net GEX is not zero

---

## Checklist 3: CALC pipeline → Redis (first GEXState in Redis)

Run when `pipeline.py` is complete.

- [ ] `pipeline.run("SPY", chain, mode=A)` completes without exception
- [ ] Output is a valid `GEXState` (all required fields non-null)
- [ ] `gex_state:SPY` key exists in Redis after pipeline run
- [ ] `gex_log` table has one row inserted in Postgres
- [ ] `gex_updated:SPY` event was published on event bus
- [ ] Structural flip and live flip are different (they should be on most days)
- [ ] Level ladder has at least 3 levels above and below spot
- [ ] Market personality tag is one of the 5 valid values

---

## Checklist 4: API → Redis (first HTTP response)

Run when `routes/gex.py` is complete and GEXState is in Redis.

- [ ] `GET /api/v1/gex/SPY` returns 200 with a valid JSON body
- [ ] Response matches GEXState schema (no missing fields, no extra fields)
- [ ] `GET /api/v1/flip/SPY` returns structural_flip, live_flip, vol_trigger, contested_zone
- [ ] `GET /api/v1/session` returns current session label and countdown
- [ ] `GET /api/v1/providers` returns status for all configured providers
- [ ] `POST /api/v1/journal` with `{"direction": "long", "ticker": "SPY"}` creates a journal entry with all auto-stamped fields populated (not null)

---

## Checklist 5: WebSocket live stream

Run when `websockets/stream.py` is complete.

- [ ] Connect to `ws://localhost:8000/ws/stream/SPY`
- [ ] Receive first message within 5 seconds of connection
- [ ] Message is a valid GEXState JSON
- [ ] After a pipeline.run() triggers a `gex_updated:SPY` event, the WebSocket client receives a new message within 2 seconds
- [ ] Disconnect and reconnect — client receives current state immediately on reconnect
- [ ] Connect to `ws://localhost:8000/ws/alerts` — fire a mock alert, verify it appears on the stream

---

## Checklist 6: FRONT → API (first live dashboard)

Run when core components are rendering.

- [ ] InstrumentSelector shows SPY/SPX/QQQ/IWM tabs, switching updates all panels
- [ ] Flip levels appear on the TradingView chart as horizontal lines with correct colors
- [ ] Level Ladder panel shows at least 3 levels above and below spot
- [ ] Market Personality badge shows correct tag and color
- [ ] Greek Dominance bar shows three percentages summing to ~100%
- [ ] Session indicator shows correct session and countdown
- [ ] Alert panel receives and displays a test alert
- [ ] After a pipeline run, the dashboard updates automatically without page refresh

---

## Checklist 7: IWM Model Validation (before trusting SPX output)

Run after first week of live data collection.

- [ ] Pull IWM GEX levels from the tool for the current session
- [ ] Pull SpotGamma IWM data for the same time
- [ ] Compare primary call wall: within 2% of SpotGamma reference
- [ ] Compare primary put wall: within 2% of SpotGamma reference
- [ ] Compare gamma flip level: within 1% of SpotGamma reference
- [ ] If any check fails by > 5%: log issue in COORDINATION_LOG.md, escalate to ARCH

---

## Notes on Failures

If any checklist item fails:
1. Log it in `COORDINATION_LOG.md` under "Open Issues"
2. Bring both the failing module's output and the consuming module's expected input to ARCH session
3. ARCH determines whether it's a contract mismatch, a bug in one module, or a schema change needed
4. Never let agents fix each other's code directly — fix via ARCH coordination
