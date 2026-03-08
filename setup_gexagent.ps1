# ============================================================
# GexAgent - Full PowerShell Setup Script
# Run this from inside your cloned repo directory
# Usage: cd C:\your\path\GexAgent  then  .\setup_gexagent.ps1
# ============================================================

# -- Step 0: Confirm you're in the right place ----------------
Write-Host "`n=== GexAgent Setup ===" -ForegroundColor Cyan
Write-Host "Current directory: $(Get-Location)" -ForegroundColor Yellow

if (-not (Test-Path "README.md")) {
    Write-Error "ERROR: Not in GexAgent root. cd into the repo first."
    exit 1
}

# -- Step 1: Create backend folder structure ------------------
Write-Host "`n[1/6] Creating backend folder structure..." -ForegroundColor Green

$folders = @(
    "backend\engines",
    "backend\providers",
    "backend\state",
    "backend\api\routes",
    "backend\api\websockets",
    "backend\api\alerts",
    "backend\api\models",
    "backend\config",
    "frontend\src\components",
    "frontend\src\store",
    "frontend\src\hooks",
    "frontend\src\types",
    "config",
    "tests\unit",
    "tests\integration",
    "tests\fixtures"
)

foreach ($folder in $folders) {
    New-Item -ItemType Directory -Path $folder -Force | Out-Null
    Write-Host "  Created: $folder" -ForegroundColor Gray
}

# -- Step 2: Move existing agent folders into backend/ --------
Write-Host "`n[2/6] Moving existing folders into backend/..." -ForegroundColor Green

$moves = @(
    @{ From = "CALC";      To = "backend\engines"   },
    @{ From = "DATA";      To = "backend\providers" },
    @{ From = "STATE";     To = "backend\state"     },
    @{ From = "API";       To = "backend\api"       },
    @{ From = "providers"; To = "backend\providers" }
)

foreach ($move in $moves) {
    if (Test-Path $move.From) {
        $files = Get-ChildItem -Path $move.From -File
        if ($files.Count -gt 0) {
            foreach ($file in $files) {
                $dest = Join-Path $move.To $file.Name
                if (-not (Test-Path $dest)) {
                    Move-Item -Path $file.FullName -Destination $dest
                    Write-Host "  Moved: $($file.Name) -> $($move.To)" -ForegroundColor Gray
                }
            }
        } else {
            Write-Host "  Skipped $($move.From) (empty)" -ForegroundColor DarkGray
        }
    }
}

# -- Step 3: Create .github/copilot-instructions.md -----------
Write-Host "`n[3/6] Creating Copilot instructions..." -ForegroundColor Green

New-Item -ItemType Directory -Path ".github" -Force | Out-Null

$copilotInstructions = @"
# GEX Tool - Copilot Instructions

## Project
Enterprise-grade personal intraday GEX analysis tool for US equity options.
Instruments: SPY, SPX/SPXW, QQQ, IWM.

## Universal Rules (apply everywhere)
- All shared models live in schemas/data_contracts.py - never define duplicates
- All shared events live in schemas/event_bus_events.py
- SPX AM contracts: is_spxw=False (3rd Friday monthly, settles at open)
- SPXW PM contracts: is_spxw=True (all other 0DTE, settles 4pm)
- Use Pydantic v2 throughout. NumPy for vectorised calculations.
- Use asyncpg for Postgres. Use aioredis for Redis.

## Folder Ownership - What Lives Where
- backend/providers/  -> data ingestion, provider normalisation, rate limiting
- backend/engines/    -> pure computation functions, no side effects, no I/O
- backend/state/      -> Redis + Postgres + event bus wrappers only
- backend/api/        -> FastAPI routes + WebSocket + scheduler, no calculations
- frontend/src/       -> React display only, never calculates, all data from API

## Cross-Folder Rules
- backend/engines/ never imports from providers/, state/, or api/
- backend/api/ never calculates - only reads from state/ and returns
- frontend/ never calculates - all values come from API or WebSocket
- schemas/ is imported by everyone - never import in the other direction
"@

Set-Content -Path ".github\copilot-instructions.md" -Value $copilotInstructions -Encoding UTF8
Write-Host "  Created: .github\copilot-instructions.md" -ForegroundColor Gray

# -- Step 4: Create __init__.py files -------------------------
Write-Host "`n[4/6] Creating __init__.py files..." -ForegroundColor Green

$initFolders = @(
    "schemas",
    "backend",
    "backend\engines",
    "backend\providers",
    "backend\state",
    "backend\api",
    "backend\api\routes",
    "backend\api\websockets",
    "backend\api\alerts",
    "backend\api\models",
    "tests",
    "tests\unit",
    "tests\integration"
)

foreach ($folder in $initFolders) {
    $initFile = Join-Path $folder "__init__.py"
    if (-not (Test-Path $initFile)) {
        New-Item -ItemType File -Path $initFile -Force | Out-Null
        Write-Host "  Created: $initFile" -ForegroundColor Gray
    }
}

# -- Step 5: Create empty starter files -----------------------
Write-Host "`n[5/6] Creating empty starter files with docstrings..." -ForegroundColor Green

$starterFiles = @{
    # STATE layer - build first
    "backend\state\redis_client.py" = @"
"""
Redis Client - Typed async wrapper for all GEX Tool Redis operations.
Every Redis read/write goes through this class.
No business logic. No calculations.
Import: from backend.state.redis_client import redis
"""
from schemas.data_contracts import (
    GEXState, StandardChain, Alert, MacroCalendarState,
    CrossInstrumentState, ProviderStatus, Provider
)
from typing import Optional
import aioredis
"@

    "backend\state\postgres_client.py" = @"
"""
Postgres Client - Typed async wrapper for all GEX Tool Postgres operations.
All writes are append-only. Never UPDATE or DELETE except trade_journal exit fields.
Import: from backend.state.postgres_client import postgres
"""
from schemas.data_contracts import GEXState, Alert, TradeJournalEntry
from typing import Optional
from datetime import datetime
import asyncpg
"@

    "backend\state\event_bus.py" = @"
"""
Event Bus - Redis pub/sub wrapper with typed publish/subscribe.
Uses a SEPARATE Redis connection from redis_client - never share connections.
Import: from backend.state.event_bus import event_bus
"""
from schemas.event_bus_events import *
from pydantic import BaseModel
from typing import Callable
import aioredis
"@

    "backend\state\session_manager.py" = @"
"""
Session Manager - Session clock and poll tier manager.
Fires SessionTransitionEvent on each session boundary.
Sessions: pre_market / morning (9:30) / mid (10:30) / power_hour (15:00) / after_hours (16:00)
"""
from schemas.data_contracts import Session
from schemas.event_bus_events import SessionTransitionEvent
from datetime import time, datetime
import pytz
"@

    # PROVIDERS layer
    "backend\providers\base.py" = @"
"""
DataProvider - Abstract base class. Every provider implements this interface.
Output is always StandardChain, StandardOHLCV, StandardQuote, StandardPosition.
Never return raw provider data to callers.
"""
from schemas.data_contracts import StandardChain, StandardOHLCV, StandardQuote, StandardPosition
from abc import ABC, abstractmethod
from typing import Optional, Callable
"@

    "backend\providers\schwab.py" = @"
"""
Schwab Provider - Primary data source.
Chain: GET /chains  |  Streaming: Schwab Level 1 WebSocket
Rate limit: ~120 req/min. Tracked via Redis rate_counter.
settlementType 'P' = SPXW (is_spxw=True), 'A' = SPX AM (is_spxw=False)
"""
from backend.providers.base import DataProvider
from schemas.data_contracts import StandardChain, StandardOHLCV, StandardQuote, StandardPosition, Provider
"@

    "backend\providers\ibkr.py" = @"
"""
IBKR Provider - Fallback 1. Uses ib_insync library.
Tick type 13 = model greeks (IV, delta, gamma, vega, theta).
100 simultaneous streaming lines default.
"""
from backend.providers.base import DataProvider
from schemas.data_contracts import StandardChain, StandardOHLCV, StandardQuote, Provider
"@

    "backend\providers\router.py" = @"
"""
ProviderRouter - Failover, rate limiting, circuit breaker, tiered polling.
Priority: Schwab -> IBKR -> Tradier
Circuit breaker: 3 consecutive failures -> failover
Rate budget: track rolling 60s count in Redis. Warn at 100, never hit 120.
"""
from backend.providers.base import DataProvider
from backend.state.redis_client import redis
from backend.state.event_bus import event_bus
from schemas.data_contracts import StandardChain, Provider
"@

    "backend\providers\cache.py" = @"
"""
Chain Cache - Delta-update cache. Stores last known chain state in Redis.
On each pull: diff against cache, return (full_chain, changed_contracts_only).
Changed = OI changed OR volume changed OR IV drift > 0.001
Saves CPU - CALC only reprocesses changed strikes.
"""
from backend.state.redis_client import redis
from schemas.data_contracts import StandardChain, RawOptionContract
"@

    # ENGINES layer - pure functions
    "backend\engines\greeks.py" = @"
"""
Greek Engine - Black-Scholes IV, Gamma, Vanna, Charm per contract.
PURE FUNCTION. No side effects. No I/O. No imports from state/ or providers/.
Input:  StandardChain + spot + risk_free + mode + session_params
Output: EnrichedChain with all greek fields populated (BS-computed, not vendor)
Vectorised with NumPy. scipy.optimize.brentq for IV solving.
"""
import numpy as np
from scipy.optimize import brentq
from scipy.stats import norm
from schemas.data_contracts import StandardChain, EnrichedChain, EnrichedContract, CalculationMode
"@

    "backend\engines\gex.py" = @"
"""
GEX Engine - GEX per strike using Mode A/B/C OI estimation.
PURE FUNCTION. Formula: GEX = gamma * oi_estimate * 100 * spot^2
Mode A: prior_oi + volume * opening_pct
Mode B: vol-weighted OI estimation
Mode C: SPXW 0DTE = 100% opening; non-0DTE uses child Mode A or B
Net GEX = sum(call_gex) - sum(put_gex)
"""
import numpy as np
from schemas.data_contracts import EnrichedChain, GEXBarChart, GEXPerStrike, CalculationMode
"@

    "backend\engines\flip.py" = @"
"""
Flip Level Calculator - Structural Flip, Live Flip, Vol Trigger, Flip Pressure.
PURE FUNCTION.
Structural Flip: from prior-day OCC OI, static for session
Live Flip: updated intraday with dampening filter
Vol Trigger: spot * exp(-atm_iv * sqrt(dte/365) * k), k=0.5
"""
import numpy as np
from schemas.data_contracts import EnrichedChain, GEXBarChart, FlipLevels
"@

    "backend\engines\regime.py" = @"
"""
Vol Regime Classifier - 5 regimes: CALM/EXPANDING/STRESSED/COLLAPSING/PINNED
PURE FUNCTION.
Input: rolling IV surface snapshots (30-min window)
Output: VolRegime + confidence tier
"""
import numpy as np
from schemas.data_contracts import VolRegime, ConfidenceTier, EnrichedChain
"@

    "backend\engines\personality.py" = @"
"""
Market Personality Tagger - Vanna-GEX Skew Ratio -> 5 personality tags.
PURE FUNCTION.
Ratio = Net Vanna Exposure / abs(Net GEX)  (both in notional: value * spot * 100)
SQUEEZE_POTENTIAL: pos GEX + ratio > 0.6
GAMMA_MAGNET:      pos GEX + ratio < 0.2
LIQUIDITY_VOID:    neg GEX + ratio < 0.2
VANNA_DRIFT:       neg GEX + ratio > 0.6
STANDARD:          ratio 0.2-0.6
"""
from schemas.data_contracts import MarketPersonality, GEXState
"@

    "backend\engines\pipeline.py" = @"
"""
GEX Pipeline - Orchestrates all engines in sequence for one instrument.
This is the ONLY engine file that has side effects (writes to Redis/Postgres).
Sequence:
  1. greeks -> 2. gex -> 3. flip -> 4. skew -> 5. vanna_charm
  6. regime -> 7. clusterer -> 8. delta_pressure -> 9. macro_calendar
  10. confidence -> 11. personality -> 12. correlator -> 13. publish
"""
from backend.engines import greeks, gex, flip, regime, personality
from backend.state.redis_client import redis
from backend.state.postgres_client import postgres
from backend.state.event_bus import event_bus
from schemas.data_contracts import StandardChain, GEXState, CalculationMode, Session
"@

    # API layer
    "backend\api\main.py" = @"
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
"@

    "backend\api\routes\gex.py" = @"
"""
GEX Routes - GET /api/v1/gex/{ticker} and related endpoints.
Reads from Redis via redis_client. Never calculates.
"""
from fastapi import APIRouter, HTTPException
from backend.state.redis_client import redis
from schemas.data_contracts import GEXState

router = APIRouter(prefix='/api/v1', tags=['gex'])
"@

    "backend\api\routes\journal.py" = @"
"""
Journal Routes - POST /api/v1/journal auto-stamps 23+ fields from current GEXState.
GET /api/v1/journal with filters. PUT /api/v1/journal/{id} for exit only.
CRITICAL: POST must stamp all fields from Redis at exact moment of call.
"""
from fastapi import APIRouter, HTTPException
from backend.state.redis_client import redis
from backend.state.postgres_client import postgres
from schemas.data_contracts import TradeJournalEntry, GEXState

router = APIRouter(prefix='/api/v1', tags=['journal'])
"@

    # Config
    "backend\config\settings.py" = @"
"""
Application settings. Loaded from environment variables or .env file.
"""
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    REDIS_URL: str = 'redis://localhost:6379/0'
    REDIS_PUBSUB_URL: str = 'redis://localhost:6379/1'
    POSTGRES_DSN: str = 'postgresql://gex:gex@localhost:5432/gex'
    SCHWAB_CLIENT_ID: str = ''
    SCHWAB_CLIENT_SECRET: str = ''
    FRED_API_KEY: str = ''
    REDIS_MAX_CONNECTIONS: int = 20
    POSTGRES_POOL_MIN: int = 2
    POSTGRES_POOL_MAX: int = 10

    class Config:
        env_file = '.env'

settings = Settings()
"@

    # Test fixtures
    "tests\fixtures\README.md" = @"
# Test Fixtures

Place sample chain JSON files here for unit tests.
- sample_chain_spy.json    -> realistic SPY chain snapshot
- sample_chain_spx.json    -> SPX chain with both AM and SPXW contracts mixed
- sample_chain_iwm.json    -> IWM chain for model validation

Generate these by calling the Schwab API once and saving the response.
"@
}

foreach ($file in $starterFiles.GetEnumerator()) {
    $path = $file.Key
    $content = $file.Value
    if (-not (Test-Path $path)) {
        Set-Content -Path $path -Value $content -Encoding UTF8
        Write-Host "  Created: $path" -ForegroundColor Gray
    } else {
        Write-Host "  Skipped (exists): $path" -ForegroundColor DarkGray
    }
}

# -- Step 6: Create .env template -----------------------------
Write-Host "`n[6/6] Creating .env template..." -ForegroundColor Green

if (-not (Test-Path ".env")) {
    $envContent = @"
# GEX Tool - Environment Variables
# Copy this to .env and fill in your values

REDIS_URL=redis://localhost:6379/0
REDIS_PUBSUB_URL=redis://localhost:6379/1
POSTGRES_DSN=postgresql://gex:gex@localhost:5432/gex

# Schwab API (OAuth 2.0)
SCHWAB_CLIENT_ID=your_client_id_here
SCHWAB_CLIENT_SECRET=your_client_secret_here
SCHWAB_REDIRECT_URI=https://localhost

# IBKR (TWS must be running locally)
IBKR_HOST=127.0.0.1
IBKR_PORT=7497
IBKR_CLIENT_ID=1

# Tradier (fallback)
TRADIER_API_KEY=your_tradier_key_here

# FRED (free, for risk-free rate)
FRED_API_KEY=your_fred_key_here

# Polygon.io (backtest only)
POLYGON_API_KEY=your_polygon_key_here
"@
    Set-Content -Path ".env" -Value $envContent -Encoding UTF8
    Write-Host "  Created: .env" -ForegroundColor Gray
}

if (-not (Test-Path ".env.example")) {
    Copy-Item ".env" ".env.example"
    Write-Host "  Created: .env.example" -ForegroundColor Gray
}

# -- Add .env to .gitignore ------------------------------------
if (-not (Test-Path ".gitignore")) {
    $gitignore = @"
# Python
__pycache__/
*.py[cod]
*.egg-info/
.eggs/
dist/
build/
.venv/
venv/
env/

# Environment
.env

# IDE
.vscode/settings.json
.idea/

# Test / coverage
.pytest_cache/
.coverage
htmlcov/

# Frontend
frontend/node_modules/
frontend/dist/

# Logs
*.log
"@
    Set-Content -Path ".gitignore" -Value $gitignore -Encoding UTF8
    Write-Host "  Created: .gitignore" -ForegroundColor Gray
} else {
    # Make sure .env is in existing .gitignore
    $existing = Get-Content ".gitignore"
    if ($existing -notcontains ".env") {
        Add-Content -Path ".gitignore" -Value "`n.env"
        Write-Host "  Added .env to existing .gitignore" -ForegroundColor Gray
    }
}

# -- Final summary ---------------------------------------------
Write-Host "`n=== Setup Complete ===" -ForegroundColor Cyan
Write-Host ""
Write-Host "Your repo structure is now:" -ForegroundColor Yellow
Get-ChildItem -Recurse -Depth 2 -Directory | 
    Where-Object { $_.FullName -notmatch "node_modules|\.git|__pycache__" } |
    ForEach-Object { Write-Host "  $($_.FullName.Replace((Get-Location).Path, ''))" -ForegroundColor Gray }

Write-Host ""
Write-Host "=== NEXT STEPS ===" -ForegroundColor Cyan
Write-Host ""
Write-Host "1. Install Python dependencies:" -ForegroundColor Yellow
Write-Host "   pip install -r requirements.txt" -ForegroundColor White
Write-Host ""
Write-Host "2. Start Redis + Postgres (Docker):" -ForegroundColor Yellow
Write-Host "   docker run -d -p 6379:6379 --name gex-redis redis:7" -ForegroundColor White
Write-Host "   docker run -d -p 5432:5432 --name gex-postgres -e POSTGRES_PASSWORD=gex -e POSTGRES_USER=gex -e POSTGRES_DB=gex postgres:15" -ForegroundColor White
Write-Host ""
Write-Host "3. Apply database schema:" -ForegroundColor Yellow
Write-Host "   psql -h localhost -U gex -d gex -f schemas/postgres_schema.sql" -ForegroundColor White
Write-Host ""
Write-Host "4. Fill in your .env file with API credentials" -ForegroundColor Yellow
Write-Host ""
Write-Host "5. Open VS Code and start building:" -ForegroundColor Yellow
Write-Host "   code ." -ForegroundColor White
Write-Host "   -> Open backend/state/redis_client.py" -ForegroundColor White
Write-Host "   -> Open schemas/data_contracts.py" -ForegroundColor White
Write-Host "   -> Open context-slices/SLICE_STATE.md" -ForegroundColor White
Write-Host "   -> Ctrl+Shift+I for Copilot Chat" -ForegroundColor White
Write-Host ""
Write-Host "Build ORDER: state/ -> providers/ -> engines/ -> api/ -> frontend/" -ForegroundColor Cyan
Write-Host ""
