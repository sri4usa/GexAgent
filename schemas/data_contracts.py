"""
GEX Tool — Shared Data Contracts
=================================
ALL agents import from this file. No agent defines its own versions of these models.
If you need a new model, propose it to ARCH first, then add it here.

This file is the source of truth for every inter-agent interface.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field


# ═══════════════════════════════════════════════════════════════════
# ENUMERATIONS
# ═══════════════════════════════════════════════════════════════════

class Instrument(str, Enum):
    SPY  = "SPY"
    SPX  = "SPX"
    SPXW = "SPXW"   # PM-settled 0DTE — separate from SPX AM
    QQQ  = "QQQ"
    IWM  = "IWM"

class OptionType(str, Enum):
    CALL = "call"
    PUT  = "put"

class CalculationMode(str, Enum):
    A = "A"   # Simple additive — morning
    B = "B"   # Vol-weighted — mid-session
    C = "C"   # 0DTE separated — power hour

class Session(str, Enum):
    PRE_MARKET  = "pre_market"
    MORNING     = "morning"      # 9:30–10:30
    MID         = "mid"          # 10:30–14:00
    POWER_HOUR  = "power_hour"   # 15:00–16:00
    AFTER_HOURS = "after_hours"

class VolRegime(str, Enum):
    CALM       = "CALM"
    EXPANDING  = "EXPANDING"
    STRESSED   = "STRESSED"
    COLLAPSING = "COLLAPSING"
    PINNED     = "PINNED"

class GreekDominance(str, Enum):
    GAMMA = "gamma"
    VANNA = "vanna"
    CHARM = "charm"

class MarketPersonality(str, Enum):
    SQUEEZE_POTENTIAL = "SQUEEZE_POTENTIAL"
    GAMMA_MAGNET      = "GAMMA_MAGNET"
    LIQUIDITY_VOID    = "LIQUIDITY_VOID"
    VANNA_DRIFT       = "VANNA_DRIFT"
    STANDARD          = "STANDARD"

class ConfidenceTier(str, Enum):
    HIGH   = "HIGH"
    MEDIUM = "MEDIUM"
    LOW    = "LOW"

class SkewRegime(str, Enum):
    ELEVATED        = "ELEVATED"
    HIGH_NORMAL     = "HIGH_NORMAL"
    BALANCED        = "BALANCED"
    CALL_BIAS       = "CALL_BIAS"
    EXTREME_CALL    = "EXTREME_CALL_BIAS"

class MacroImpact(str, Enum):
    HIGH   = "HIGH"
    MEDIUM = "MEDIUM"
    LOW    = "LOW"

class Provider(str, Enum):
    SCHWAB  = "schwab"
    IBKR    = "ibkr"
    TRADIER = "tradier"
    POLYGON = "polygon"


# ═══════════════════════════════════════════════════════════════════
# RAW DATA — OUTPUT OF DATA AGENT, INPUT TO CALC AGENT
# ═══════════════════════════════════════════════════════════════════

class RawOptionContract(BaseModel):
    """Single option contract from provider. DATA agent produces, CALC agent consumes."""
    ticker:          str
    expiry:          str               # "YYYY-MM-DD"
    strike:          float
    option_type:     OptionType
    is_0dte:         bool
    is_spxw:         bool              # True = PM-settled SPXW, False = AM SPX
    bid:             float
    ask:             float
    last:            float
    volume:          int
    open_interest:   int               # prior-day OCC OI
    iv:              Optional[float]   # vendor IV (validation only, not primary)
    delta:           Optional[float]   # vendor delta (validation only)
    gamma:           Optional[float]   # vendor gamma (validation only)
    vega:            Optional[float]
    theta:           Optional[float]
    provider:        Provider
    fetched_at:      datetime

class StandardChain(BaseModel):
    """Full options chain. DATA agent produces, CALC agent consumes."""
    ticker:      str
    spot:        float
    fetched_at:  datetime
    provider:    Provider
    contracts:   list[RawOptionContract]

class StandardOHLCV(BaseModel):
    """Intraday bars. DATA agent produces, CALC agent consumes."""
    ticker:     str
    timeframe:  str           # "1m", "5m", "15m"
    bars:       list[dict]    # [{t, o, h, l, c, v}]
    provider:   Provider

class StandardQuote(BaseModel):
    """Real-time underlying quote."""
    ticker:    str
    bid:       float
    ask:       float
    last:      float
    volume:    int
    timestamp: datetime

class StandardPosition(BaseModel):
    """Brokerage account position."""
    ticker:    str
    strike:    float
    expiry:    str
    option_type: OptionType
    quantity:  int
    avg_cost:  float


# ═══════════════════════════════════════════════════════════════════
# ENRICHED CHAIN — OUTPUT OF GREEK ENGINE
# ═══════════════════════════════════════════════════════════════════

class EnrichedContract(BaseModel):
    """Contract with BS-computed greeks. Greek Engine produces, GEX Engine consumes."""
    # Identity (copied from RawOptionContract)
    ticker:        str
    expiry:        str
    strike:        float
    option_type:   OptionType
    is_0dte:       bool
    is_spxw:       bool
    volume:        int
    open_interest: int

    # BS-computed (primary — never use vendor greeks for GEX calc)
    iv_computed:   float
    gamma:         float
    vanna:         float
    charm:         float
    delta:         float
    theta:         float

    # OI estimate (Mode A/B/C output)
    oi_estimate:   float


class EnrichedChain(BaseModel):
    """Full chain with computed greeks. Greek Engine produces."""
    ticker:      str
    spot:        float
    risk_free:   float
    computed_at: datetime
    mode:        CalculationMode
    contracts:   list[EnrichedContract]


# ═══════════════════════════════════════════════════════════════════
# GEX STATE — OUTPUT OF GEX ENGINE, STORED IN REDIS
# ═══════════════════════════════════════════════════════════════════

class GEXPerStrike(BaseModel):
    strike:    float
    expiry:    str
    call_gex:  float
    put_gex:   float
    net_gex:   float
    is_0dte:   bool
    is_spxw:   bool

class GEXBarChart(BaseModel):
    """Data for the GEX bar chart frontend component."""
    ticker:    str
    strikes:   list[GEXPerStrike]
    expiry_filter: str    # "all", "0dte", "weekly", "monthly", "quarterly"

class LevelItem(BaseModel):
    """One row in the Level Ladder."""
    level_type:   str          # "call_wall_primary", "put_wall_secondary", "live_flip", etc.
    price:        float
    distance_pts: float        # positive = above spot, negative = below
    distance_pct: float
    gex_weight:   float
    confidence:   ConfidenceTier
    void_before:  bool         # is there a void zone between spot and this level?

class FlipLevels(BaseModel):
    structural_flip: float
    live_flip:       float
    vol_trigger:     float
    contested_zone_low:  float
    contested_zone_high: float
    conviction_gap:  float     # distance between structural and live flip
    flip_pressure:   str       # "LOW", "MEDIUM", "HIGH"

class KeyLevels(BaseModel):
    primary_call_wall:    float
    secondary_call_wall:  Optional[float]
    tertiary_call_wall:   Optional[float]
    primary_put_wall:     float
    secondary_put_wall:   Optional[float]
    tertiary_put_wall:    Optional[float]
    gamma_pin:            float
    pin_strength:         float          # 0–100
    void_zones:           list[tuple[float, float]]   # [(low, high), ...]

class GEXState(BaseModel):
    """
    The canonical live GEX state for one instrument.
    Stored in Redis at: gex_state:{ticker}
    Published via WebSocket on every update.
    Appended to Postgres on every publish.
    """
    ticker:              str
    spot:                float
    computed_at:         datetime
    session:             Session
    mode:                CalculationMode
    provider:            Provider

    # Core GEX
    net_gex:             float
    normalized_gex_score: float     # Z-score vs rolling history
    bar_chart:           GEXBarChart

    # Levels
    flip_levels:         FlipLevels
    key_levels:          KeyLevels
    level_ladder:        list[LevelItem]   # sorted nearest to farthest

    # Regime
    vol_regime:          VolRegime
    regime_confidence:   ConfidenceTier
    greek_dominance:     dict[str, float]  # {"gamma": 0.78, "vanna": 0.15, "charm": 0.07}
    market_personality:  MarketPersonality
    vanna_gex_ratio:     float
    vanna_exposure:      float
    charm_exposure:      float

    # Skew
    put_call_skew_pct:   float
    skew_regime:         SkewRegime
    rv_iv_spread:        float             # IV premium/discount

    # Flow
    delta_pressure_score:  float
    delta_pressure_direction: str          # "bullish", "bearish", "neutral"
    flip_pressure:         str             # "LOW", "MEDIUM", "HIGH"

    # Confidence
    level_confidence:    ConfidenceTier
    confidence_factors:  dict[str, str]   # factor → signal

    # Events
    macro_event_flag:    Optional[str]     # event name or None
    macro_event_minutes: Optional[int]     # minutes to event
    opex_days:           int               # days to next expiry
    opex_week:           bool

    # Meta
    was_published:       bool


# ═══════════════════════════════════════════════════════════════════
# CROSS-INSTRUMENT STATE
# ═══════════════════════════════════════════════════════════════════

class CrossInstrumentState(BaseModel):
    """Output of the correlator. Stored in Redis at: cross_instrument_state"""
    computed_at:       datetime
    agreement_score:   int              # 0–4 (how many instruments agree on regime)
    instruments:       dict[str, str]   # ticker → personality tag
    divergence_flags:  list[str]        # ["SPX_SQUEEZE_vs_IWM_VOID", ...]
    implication:       str              # natural language summary


# ═══════════════════════════════════════════════════════════════════
# MACRO CALENDAR
# ═══════════════════════════════════════════════════════════════════

class MacroEvent(BaseModel):
    event:   str              # "FOMC", "CPI", "NFP", etc.
    date:    str              # "YYYY-MM-DD"
    time:    str              # "14:00" EST
    impact:  MacroImpact

class MacroCalendarState(BaseModel):
    """Current macro event context. Stored in Redis at: macro_calendar_state"""
    next_event:         Optional[MacroEvent]
    minutes_to_event:   Optional[int]
    proximity_label:    str      # "NONE", "APPROACHING", "IMMINENT", "DURING", "POST_SETTLING"
    reliability_modifier: str    # "NONE", "REDUCE_ONE_TIER", "OVERRIDE_LOW"


# ═══════════════════════════════════════════════════════════════════
# ALERTS
# ═══════════════════════════════════════════════════════════════════

class Alert(BaseModel):
    alert_id:   str
    ticker:     str
    alert_type: str            # e.g. "LIVE_FLIP_CROSSED", "PIN_BREAK"
    color:      str            # "RED", "ORANGE", "AMBER", "BLUE", "YELLOW", "WHITE", "PURPLE"
    priority:   str            # "critical", "high", "medium", "low", "info"
    message:    str
    triggered_at: datetime
    context:    dict           # whatever data is relevant to this alert


# ═══════════════════════════════════════════════════════════════════
# TRADE JOURNAL
# ═══════════════════════════════════════════════════════════════════

class TradeJournalEntry(BaseModel):
    """All fields. Auto-stamped fields are filled from GEXState at entry time."""
    # Trader input
    direction:   str           # "long", "short"
    notes:       Optional[str]

    # Auto-stamped from system
    timestamp:              datetime
    ticker:                 str
    session:                Session
    entry_price:            float
    calculation_mode:       CalculationMode
    vol_regime:             VolRegime
    regime_confidence:      ConfidenceTier
    greek_dominance_primary: GreekDominance
    greek_pct:              dict[str, float]
    market_personality:     MarketPersonality
    net_gex_direction:      str
    normalized_gex_score:   float
    structural_flip:        float
    structural_flip_distance: float
    live_flip:              float
    live_flip_distance:     float
    vol_trigger:            float
    vol_trigger_distance:   float
    delta_pressure_score:   float
    delta_pressure_direction: str
    put_call_skew_regime:   SkewRegime
    flip_pressure:          str
    in_contested_zone:      bool
    gamma_trap_active:      bool
    gamma_trap_strike:      Optional[float]
    level_confidence:       ConfidenceTier
    level_confidence_reason: str
    macro_event_flag:       Optional[str]
    nearest_pin_strike:     float
    nearest_pin_strength:   float
    nearest_wall_strike:    float
    nearest_wall_type:      str
    nearest_wall_distance:  float
    expected_move_upper:    float
    expected_move_lower:    float


# ═══════════════════════════════════════════════════════════════════
# PROVIDER HEALTH
# ═══════════════════════════════════════════════════════════════════

class ProviderStatus(BaseModel):
    provider:    Provider
    is_healthy:  bool
    is_active:   bool
    last_check:  datetime
    error_count: int
    rate_used:   int           # requests in last 60 seconds
