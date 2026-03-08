"""
FastAPI application entry point.
Run with: uvicorn backend.api.main:app --reload --port 8000
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title='GEX Tool API', version='1.0.0')

app.add_middleware(
    CORSMiddleware,
    allow_origins=['http://localhost:5173'],
    allow_methods=['*'],
    allow_headers=['*'],
)
from schemas.data_contracts import *
from backend.state.redis_client import GEXRedisClient
from backend.state.postgres_client import GEXPostgresClient
from fastapi import Depends, HTTPException
import asyncio

# State clients
redis_client = GEXRedisClient()
postgres_client = GEXPostgresClient()

# --- REST Endpoints ---

@app.on_event("startup")
async def startup():
    await redis_client.connect()
    await postgres_client.connect()

@app.on_event("shutdown")
async def shutdown():
    await redis_client.close()
    await postgres_client.close()

# 1. Instruments
@app.get("/api/v1/instruments", response_model=list[str])
async def get_instruments():
    return ["SPY", "SPX", "QQQ", "IWM"]

# 2. GEX State
@app.get("/api/v1/gex/{ticker}", response_model=GEXState)
async def get_gex_state(ticker: str):
    state = await redis_client.get_gex_state(ticker)
    if not state:
        raise HTTPException(status_code=404, detail="GEX state not found")
    return state

# 3. GEX Bar Chart (single expiry)
@app.get("/api/v1/gex/{ticker}/expiry/{expiry}", response_model=GEXBarChart)
async def get_gex_bar_chart(ticker: str, expiry: str):
    state = await redis_client.get_gex_state(ticker)
    if not state:
        raise HTTPException(status_code=404, detail="GEX state not found")
    filtered = [s for s in state.bar_chart.strikes if s.expiry == expiry]
    return GEXBarChart(
        ticker=state.ticker,
        strikes=filtered,
        expiry_filter=expiry
    )

# 4. Flip Levels
@app.get("/api/v1/flip/{ticker}", response_model=FlipLevels)
async def get_flip_levels(ticker: str):
    state = await redis_client.get_gex_state(ticker)
    if not state:
        raise HTTPException(status_code=404, detail="GEX state not found")
    return state.flip_levels

# 5. Skew
@app.get("/api/v1/skew/{ticker}")
async def get_skew(ticker: str):
    state = await redis_client.get_gex_state(ticker)
    if not state:
        raise HTTPException(status_code=404, detail="GEX state not found")
    return {
        "put_call_skew_pct": state.put_call_skew_pct,
        "skew_regime": state.skew_regime,
        "rv_iv_spread": state.rv_iv_spread,
        "atm_iv": getattr(state.bar_chart, "atm_iv", None)
    }

# 6. Regime
@app.get("/api/v1/regime/{ticker}")
async def get_regime(ticker: str):
    state = await redis_client.get_gex_state(ticker)
    if not state:
        raise HTTPException(status_code=404, detail="GEX state not found")
    return {
        "vol_regime": state.vol_regime,
        "regime_confidence": state.regime_confidence,
        "greek_dominance": state.greek_dominance,
        "market_personality": state.market_personality,
        "vanna_gex_ratio": state.vanna_gex_ratio,
        "vanna_exposure": state.vanna_exposure,
        "charm_exposure": state.charm_exposure
    }

# 7. Delta Pressure
@app.get("/api/v1/delta-pressure/{ticker}")
async def get_delta_pressure(ticker: str):
    dp = await redis_client.get_delta_pressure(ticker)
    if not dp:
        raise HTTPException(status_code=404, detail="Delta pressure not found")
    return dp

# 8. Unusual OI
@app.get("/api/v1/unusual-oi/{ticker}")
async def get_unusual_oi(ticker: str):
    chain = await redis_client.get_chain_last_pull(ticker)
    if not chain:
        return []
    # Filter for unusual OI (example logic: volume_oi_ratio > 2)
    result = []
    for c in chain.contracts:
        ratio = c.volume / (c.open_interest or 1)
        if ratio > 2:
            result.append({
                "strike": c.strike,
                "expiry": c.expiry,
                "option_type": c.option_type,
                "volume_oi_ratio": ratio,
                "distance_from_spot": abs(chain.spot - c.strike)
            })
    return result

# 9. Session
@app.get("/api/v1/session")
async def get_session():
    ctx = await redis_client.get_session_context()
    if not ctx:
        raise HTTPException(status_code=404, detail="Session context not found")
    return ctx

# 10. Macro Calendar
@app.get("/api/v1/macro-calendar", response_model=MacroCalendarState)
async def get_macro_calendar():
    state = await redis_client.get_macro_calendar_state()
    if not state:
        raise HTTPException(status_code=404, detail="Macro calendar not found")
    return state

# 11. Opex Calendar
@app.get("/api/v1/opex-calendar")
async def get_opex_calendar():
    # Example: fetch from GEXState for SPX
    state = await redis_client.get_gex_state("SPX")
    if not state:
        raise HTTPException(status_code=404, detail="Opex calendar not found")
    return {
        "next_expiry": getattr(state, "next_expiry", None),
        "days_to_expiry": getattr(state, "opex_days", None),
        "opex_week": getattr(state, "opex_week", None),
        "upcoming": []  # Extend if available
    }

# 12. Positions
@app.get("/api/v1/positions", response_model=list[StandardPosition])
async def get_positions():
    # Example: fetch from chain cache or DATA router
    # Placeholder: return empty list
    return []

# 13. Alerts
@app.get("/api/v1/alerts", response_model=list[Alert])
async def get_alerts():
    alerts = await redis_client.get_recent_alerts(50)
    return alerts
