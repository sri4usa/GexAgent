"""
GEX Tool — Event Bus Event Types
==================================
All events that flow through Redis pub/sub.
Every event has: channel, publisher, payload schema.
Subscribers must handle unknown fields gracefully (forward compatibility).
"""

from datetime import datetime
from pydantic import BaseModel
from typing import Optional
from schemas.data_contracts import Session, VolRegime, MarketPersonality, Provider


# ═══════════════════════════════════════════════════════════════════
# GEX EVENTS
# ═══════════════════════════════════════════════════════════════════

class GEXUpdatedEvent(BaseModel):
    """
    Channel: gex_updated:{ticker}
    Publisher: CALC (GEX Engine, after writing to Redis)
    Subscribers: WebSocket broadcaster, Alert Manager
    """
    ticker:     str
    state_key:  str           # Redis key: "gex_state:{ticker}"
    computed_at: datetime
    net_gex:    float
    session:    Session


class FlipChangedEvent(BaseModel):
    """
    Channel: flip_changed:{ticker}
    Publisher: CALC (Flip Level Calculator)
    Subscribers: Alert Manager, WebSocket broadcaster, Postgres logger
    """
    ticker:       str
    flip_type:    str           # "live" or "structural"
    old_value:    float
    new_value:    float
    direction:    str           # "moved_up", "moved_down"
    magnitude:    float         # abs change in points
    changed_at:   datetime


class PriceFlipCrossedEvent(BaseModel):
    """
    Channel: price_flip_crossed:{ticker}
    Publisher: CALC (monitors spot vs flip)
    Subscribers: Alert Manager
    Triggered when spot price crosses either flip level.
    """
    ticker:       str
    flip_type:    str           # "live" or "structural"
    flip_level:   float
    spot:         float
    direction:    str           # "crossed_above", "crossed_below"
    crossed_at:   datetime


# ═══════════════════════════════════════════════════════════════════
# REGIME EVENTS
# ═══════════════════════════════════════════════════════════════════

class RegimeChangedEvent(BaseModel):
    """
    Channel: regime_changed:{ticker}
    Publisher: CALC (Vol Regime Classifier)
    Subscribers: Greek Dominance Calculator, Alert Manager
    """
    ticker:       str
    old_regime:   VolRegime
    new_regime:   VolRegime
    confidence:   str
    changed_at:   datetime


class PersonalityChangedEvent(BaseModel):
    """
    Channel: personality_changed:{ticker}
    Publisher: CALC (Market Personality Tagger)
    Subscribers: Alert Manager, WebSocket broadcaster
    """
    ticker:       str
    old_tag:      MarketPersonality
    new_tag:      MarketPersonality
    vanna_gex_ratio: float
    changed_at:   datetime


# ═══════════════════════════════════════════════════════════════════
# MACRO / CALENDAR EVENTS
# ═══════════════════════════════════════════════════════════════════

class MacroEventImminent(BaseModel):
    """
    Channel: macro_event_imminent
    Publisher: API Scheduler (macro calendar checker)
    Subscribers: Alert Manager, CALC (Confidence Scorer)
    Fired at: 120 min, 15 min, and 5 min before event
    """
    event_name:     str
    minutes_away:   int
    impact:         str         # "HIGH", "MEDIUM", "LOW"
    proximity_label: str        # "APPROACHING", "IMMINENT"
    fired_at:       datetime


class MacroEventOccurred(BaseModel):
    """
    Channel: macro_event_occurred
    Publisher: API Scheduler
    Subscribers: Alert Manager, CALC (sets 30-min settling period)
    """
    event_name:     str
    occurred_at:    datetime


# ═══════════════════════════════════════════════════════════════════
# PROVIDER EVENTS
# ═══════════════════════════════════════════════════════════════════

class ProviderFailoverEvent(BaseModel):
    """
    Channel: provider_failover
    Publisher: DATA (ProviderRouter)
    Subscribers: API (status update), Postgres logger, Alert Manager
    """
    from_provider:  Provider
    to_provider:    Provider
    reason:         str         # "rate_limit", "timeout", "error", "health_fail"
    failed_at:      datetime


class RateLimitApproachingEvent(BaseModel):
    """
    Channel: rate_limit_approaching
    Publisher: DATA (rate counter monitor)
    Subscribers: DATA (all pollers — they reduce frequency)
    Fired when rolling 60s count > 100
    """
    current_rate:   int
    threshold:      int         # 100
    recommended_action: str     # "downgrade_tier2_to_tier3"
    fired_at:       datetime


# ═══════════════════════════════════════════════════════════════════
# PRICE ALERT TRIGGERS (computed by CALC, consumed by Alert Manager)
# ═══════════════════════════════════════════════════════════════════

class PinBreakEvent(BaseModel):
    """Channel: pin_break:{ticker}"""
    ticker:         str
    pin_strike:     float
    pin_strength:   float
    spot:           float
    move_pct:       float
    broke_at:       datetime

class PutWallApproachEvent(BaseModel):
    """Channel: put_wall_approach:{ticker}"""
    ticker:         str
    put_wall:       float
    spot:           float
    distance_pct:   float       # < 0.5% triggers alert
    below_flip:     bool
    detected_at:    datetime

class GammaTrapDetectedEvent(BaseModel):
    """Channel: gamma_trap:{ticker}"""
    ticker:         str
    trap_strike:    float
    net_gex:        float
    call_oi_concentration: float
    direction:      str         # "upside" or "downside"
    detected_at:    datetime

class UnusualOISpikeEvent(BaseModel):
    """Channel: unusual_oi:{ticker}"""
    ticker:         str
    strike:         float
    expiry:         str
    option_type:    str
    volume_oi_ratio: float
    threshold:      float
    distance_from_spot: float
    detected_at:    datetime


# ═══════════════════════════════════════════════════════════════════
# SYSTEM EVENTS
# ═══════════════════════════════════════════════════════════════════

class SessionTransitionEvent(BaseModel):
    """
    Channel: session_transition
    Publisher: API Scheduler
    Subscribers: CALC (adjusts refresh thresholds), DATA (adjusts poll tiers)
    """
    from_session:   str
    to_session:     Session
    transitioned_at: datetime
    new_poll_tiers: dict        # ticker → tier number

class WebSocketPriceThresholdEvent(BaseModel):
    """
    Channel: ws_price_threshold:{ticker}
    Publisher: DATA (WebSocket price monitor)
    Subscribers: DATA (chain pull trigger — bypasses tier timer)
    Fired when underlying moves > configurable threshold (default 0.1%)
    """
    ticker:         str
    old_price:      float
    new_price:      float
    move_pct:       float
    fired_at:       datetime
