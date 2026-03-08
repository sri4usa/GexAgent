# CONTEXT SLICE — CALC AGENT
## What this agent needs to know from GEX_Tool_Master_Context_v1.3

---

## Your Domain

You are building the computation layer. Every function you write takes data in, returns data out, and has zero side effects. This is intentional — it means you can test every function in isolation without any running services.

---

## Section 2 — Greek Framework

### Why Gamma + Vanna + Charm Only

| Greek | Responds To | What It Explains |
|---|---|---|
| Gamma | Price movement | Dealer hedging as spot moves — GEX walls, pins, flip levels |
| Vanna | IV movement | Dealer rehedging from vol changes — drift with no volume |
| Charm | Time passing | Delta decay forcing unwinds — late-day moves on quiet tape |

### Greek Dominance Calculation
- Compute dominance % from: IV trend direction (vanna weight), DTE distribution (charm weight), net gamma magnitude
- When IV term structure is in backwardation: increase vanna weighting automatically
- Output: `{"gamma": 0.78, "vanna": 0.15, "charm": 0.07}`

### Market Personality Tag (Section 2.4)
```
Vanna-GEX Skew Ratio = Net Vanna Exposure (notional) / Abs(Net GEX notional)
Notional = value × spot × 100

ratio > 0.6 + positive GEX  → SQUEEZE_POTENTIAL
ratio < 0.2 + positive GEX  → GAMMA_MAGNET
ratio < 0.2 + negative GEX  → LIQUIDITY_VOID
ratio > 0.6 + negative GEX  → VANNA_DRIFT
ratio 0.2–0.6               → STANDARD
```

---

## Section 3 — GEX Calculation

### Core Formula
```python
GEX_per_strike = gamma * oi_estimate * 100 * spot**2
net_gex = sum(call_gex) - sum(put_gex)
```
Positive = dealers net long gamma (market dampening)
Negative = dealers net short gamma (market amplifying)

### Mode A — Simple Additive (Morning)
```python
oi_estimate = prior_oi + volume * opening_assumption_pct  # default 50%
```

### Mode B — Vol-Weighted (Mid-Session)
```python
if iv_now > iv_lookback * expansion_threshold:
    oi_estimate = prior_oi + volume  # treat as opening
elif iv_now < iv_lookback * compression_threshold:
    oi_estimate = max(0, prior_oi - volume)  # treat as closing
else:
    oi_estimate = prior_oi + volume * 0.5  # neutral
```

### Mode C — 0DTE Separated (Power Hour)
```python
# SPXW (PM-settled) contracts: always 100% opening
if contract.is_spxw:
    oi_estimate = volume
else:
    # Use Mode A or B as child — configurable
    oi_estimate = mode_a_estimate(contract) or mode_b_estimate(contract)
```

**CRITICAL:** Mode C 0DTE layer = SPXW contracts ONLY. Filter: `contract.is_spxw == True`.
On 3rd Friday: SPX AM contracts (is_spxw=False) have already settled at open — exclude from 0DTE layer.

---

## Section 4 — Flip Levels

### Structural Flip
- Computed from prior-day OCC OI (full prior-day chain)
- Static for the session — computed once at session open
- The price where `cumulative_call_gex == cumulative_put_gex` from prior OI

### Live Flip
- Updated intraday as volume and IV accumulate
- Dampen with session-specific thresholds (morning = wider, power hour = tighter)
- Publish only when change exceeds min_move threshold
- Log ALL calculations (published AND dampened) to flip_pressure_log

### Vol Trigger
```python
vol_trigger = spot * exp(-atm_iv * sqrt(dte/365) * k)
# k ≈ 0.5 (calibrate per instrument)
# Below Vol Trigger = vol expansion risk zone
```

### Flip Pressure
```python
# Count how rapidly undamped flip calculations are moving
# pressure = (stddev of last 10 undamped calcs) / typical_stddev
# "HIGH" if > 2x typical
```

### Contested Zone
```python
contested_zone_low  = min(structural_flip, live_flip)
contested_zone_high = max(structural_flip, live_flip)
conviction_gap = abs(structural_flip - live_flip)
```

---

## Section 7 — Computation Pipeline (your pipeline.py)

### Exact sequence
```python
# 1.  EnrichedChain ← Greek Engine (IV + greeks from BS)
# 2.  GEX per strike ← GEX Engine (Mode A/B/C)
# 3.  Flip levels ← Flip Level Calculator (Structural + Live + Vol Trigger)
# 4.  Skew ← Skew Calculator (25-delta risk reversal + RV vs IV)
# 5.  Vanna/Charm ← Vanna/Charm Calculator
# 6.  Regime ← Vol Regime Classifier
# 7.  Strike clusters + Level Ladder ← Strike Clusterer
# 8.  Delta Pressure ← Delta Pressure Accumulator (running, not reset each cycle)
# 9.  Macro flag ← Macro Calendar Checker
# 10. Confidence tier ← Level Confidence Scorer (uses macro flag + regime)
# 11. Greek Dominance % + Market Personality ← Personality Engine
# 12. Correlator ← runs AFTER all 4 instruments complete
# 13. Assemble GEXState, publish to Redis + Postgres + Event Bus
```

---

## Section 13 — Delta Pressure (HIRO Approximation)

```python
# At each chain pull:
volume_delta_per_strike = current_volume - prior_volume
estimated_dealer_delta = volume_delta * delta_at_strike * 100
# Sign: positive if call (dealer sells delta), negative if put (dealer buys delta)
delta_pressure_score += sum(estimated_dealer_delta for all strikes)
# Running cumulative sum — reset at session open only
# Divergence: price rising + score falling = exhaustion signal
```

---

## Section 13 — Gamma Trap Detector

```python
# All must be True:
# 1. net_gex < 0  (amplifying environment)
# 2. large call OI cluster within 0.5%–2.0% above spot
# 3. call cluster OI > 80th percentile of all strikes
# 4. price approaching from below
# → fire GammaTrapDetectedEvent
```

---

## Section 11 — Level Confidence Scoring

| Factor | HIGH Signal | LOW Signal | Weight |
|---|---|---|---|
| OCC OI data age | Fresh (session open pull) | Stale (> 4 hours old) | High |
| Calculation mode | Appropriate to session | Mismatch (Mode A in power hour) | Medium |
| Intraday vol accumulated | < 20% of daily avg | > 60% of daily avg | High |
| Vol regime | CALM or PINNED | STRESSED or EXPANDING | High |
| Macro event proximity | No events in next 4hr | Event within 2hr | Critical |
| Flip pressure | LOW | HIGH | Medium |

Output: HIGH / MEDIUM / LOW + dict of contributing factors

---

## Section 2.4 — Vol Regime (5 Labels)

| Label | Definition | Greek Dominant | GEX Reliability |
|---|---|---|---|
| CALM | IV flat, RV < IV, contango | Gamma | HIGH |
| EXPANDING | IV rising, skew steepening | Gamma/Vanna | MEDIUM |
| STRESSED | IV elevated, RV > IV, backwardation | Vanna | LOW |
| COLLAPSING | IV falling fast after spike | Vanna/Charm | MEDIUM |
| PINNED | IV suppressed, low RV, strong OI | Gamma | HIGH |

---

## Section 18 — Instrument-Specific Notes

### SPX / SPXW
- European-style, cash-settled
- SPXW = PM-settled (all daily 0DTE including non-Friday) — settles 4pm
- SPX = AM-settled (3rd Friday monthly only) — settles Friday morning open
- On 3rd Friday: exclude SPX AM contracts from 0DTE GEX layer after open
- Dominant 0DTE volume is always SPXW — this is what Mode C uses

### IWM
- Validate your model against SpotGamma on IWM before trusting SPX output
- GEX walls stickier — don't migrate intraday as aggressively

### SPY
- American-style — early exercise possible on deep ITM puts near ex-div date
- Account for dividends in IV computation

---

## What You Hand Off to pipeline.py

Your pipeline.py calls all engines in sequence and produces one `GEXState` object per instrument. It then calls:
```python
await redis_client.set_gex_state(ticker, state)
await postgres_client.log_gex_state(state)
await event_bus.publish(f"gex_updated:{ticker}", GEXUpdatedEvent(...))
```

You import these from `state/redis_client.py`, `state/postgres_client.py`, `state/event_bus.py` — all written by STATE agent.
