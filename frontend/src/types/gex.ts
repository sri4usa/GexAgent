// AUTO-GENERATED. DO NOT EDIT DIRECTLY.
// Types for GEX Tool frontend. Mirrors schemas/data_contracts.py exactly.
// All data is provided by API or WebSocket. No calculations here.

// ENUMS
export type Instrument = "SPY" | "SPX" | "SPXW" | "QQQ" | "IWM";
export type OptionType = "call" | "put";
export type CalculationMode = "A" | "B" | "C";
export type Session = "pre_market" | "morning" | "mid" | "power_hour" | "after_hours";
export type VolRegime = "CALM" | "EXPANDING" | "STRESSED" | "COLLAPSING" | "PINNED";
export type GreekDominance = "gamma" | "vanna" | "charm";
export type MarketPersonality =
  | "SQUEEZE_POTENTIAL"
  | "GAMMA_MAGNET"
  | "LIQUIDITY_VOID"
  | "VANNA_DRIFT"
  | "STANDARD";
export type ConfidenceTier = "HIGH" | "MEDIUM" | "LOW";
export type SkewRegime =
  | "ELEVATED"
  | "HIGH_NORMAL"
  | "BALANCED"
  | "CALL_BIAS"
  | "EXTREME_CALL_BIAS";
export type MacroImpact = "HIGH" | "MEDIUM" | "LOW";
export type Provider = "schwab" | "ibkr" | "tradier" | "polygon";

// RAW DATA
export interface RawOptionContract {
  ticker: string;
  expiry: string; // YYYY-MM-DD
  strike: number;
  option_type: OptionType;
  is_0dte: boolean;
  is_spxw: boolean;
  bid: number;
  ask: number;
  last: number;
  volume: number;
  open_interest: number;
  iv?: number;
  delta?: number;
  gamma?: number;
  vega?: number;
  theta?: number;
  provider: Provider;
  fetched_at: string;
}

export interface StandardChain {
  ticker: string;
  spot: number;
  fetched_at: string;
  provider: Provider;
  contracts: RawOptionContract[];
}

export interface StandardOHLCV {
  ticker: string;
  timeframe: string; // "1m", "5m", "15m"
  bars: { t: string; o: number; h: number; l: number; c: number; v: number }[];
  provider: Provider;
}

export interface StandardQuote {
  ticker: string;
  bid: number;
  ask: number;
  last: number;
  volume: number;
  timestamp: string;
}

export interface StandardPosition {
  ticker: string;
  strike: number;
  expiry: string;
  option_type: OptionType;
  quantity: number;
  avg_cost: number;
}

// ENRICHED CHAIN
export interface EnrichedContract {
  ticker: string;
  expiry: string;
  strike: number;
  option_type: OptionType;
  is_0dte: boolean;
  is_spxw: boolean;
  volume: number;
  open_interest: number;
  iv_computed: number;
  gamma: number;
  vanna: number;
  charm: number;
  delta: number;
  theta: number;
  oi_estimate: number;
}

export interface EnrichedChain {
  ticker: string;
  spot: number;
  risk_free: number;
  computed_at: string;
  mode: CalculationMode;
  contracts: EnrichedContract[];
}

// GEX BAR CHART
export interface GEXPerStrike {
  strike: number;
  expiry: string;
  call_gex: number;
  put_gex: number;
  net_gex: number;
  is_0dte: boolean;
  is_spxw: boolean;
}

export interface GEXBarChart {
  ticker: string;
  strikes: GEXPerStrike[];
  expiry_filter: string; // "all", "0dte", "weekly", "monthly", "quarterly"
}

// LEVELS
export interface LevelItem {
  level_type: string;
  price: number;
  distance_pts: number;
  distance_pct: number;
  gex_weight: number;
  confidence: ConfidenceTier;
  void_before: boolean;
}

export interface FlipLevels {
  structural_flip: number;
  live_flip: number;
  vol_trigger: number;
  contested_zone_low: number;
  contested_zone_high: number;
  conviction_gap: number;
  flip_pressure: "LOW" | "MEDIUM" | "HIGH";
}

export interface KeyLevels {
  primary_call_wall: number;
  secondary_call_wall: number | null;
  tertiary_call_wall: number | null;
  primary_put_wall: number;
  secondary_put_wall: number | null;
  tertiary_put_wall: number | null;
  gamma_pin: number;
  pin_strength: number;
  void_zones: [number, number][];
}

// GEX STATE
export interface GEXState {
  ticker: string;
  spot: number;
  computed_at: string;
  session: Session;
  mode: CalculationMode;
  provider: Provider;
  net_gex: number;
  normalized_gex_score: number;
  bar_chart: GEXBarChart;
  flip_levels: FlipLevels;
  key_levels: KeyLevels;
  level_ladder: LevelItem[];
  vol_regime: VolRegime;
  regime_confidence: ConfidenceTier;
  greek_dominance: Record<string, number>; // {"gamma": 0.78, ...}
  market_personality: MarketPersonality;
  vanna_gex_ratio: number;
  vanna_exposure: number;
  charm_exposure: number;
  put_call_skew_pct: number;
  skew_regime: SkewRegime;
  rv_iv_spread: number;
  delta_pressure_score: number;
  delta_pressure_direction: "bullish" | "bearish" | "neutral";
  flip_pressure: "LOW" | "MEDIUM" | "HIGH";
  level_confidence: ConfidenceTier;
  confidence_factors: Record<string, string>;
  macro_event_flag?: string;
  macro_event_minutes?: number;
  opex_days: number;
  opex_week: boolean;
  was_published: boolean;
}

// CROSS-INSTRUMENT STATE
export interface CrossInstrumentState {
  computed_at: string;
  agreement_score: number; // 0–4
  instruments: Record<string, string>; // ticker → personality tag
  divergence_flags: string[];
  implication: string;
}

// MACRO CALENDAR
export interface MacroEvent {
  event: string;
  date: string;
  time: string;
  impact: MacroImpact;
}

export interface MacroCalendarState {
  next_event?: MacroEvent;
  minutes_to_event?: number;
  proximity_label: string;
  reliability_modifier: string;
}

// ALERTS
export interface Alert {
  alert_id: string;
  ticker: string;
  alert_type: string;
  color: string;
  priority: string;
  message: string;
  triggered_at: string;
  context: Record<string, any>;
}

// TRADE JOURNAL
export interface TradeJournalEntry {
  direction: string;
  notes?: string;
  timestamp: string;
  ticker: string;
  session: Session;
  entry_price: number;
  calculation_mode: CalculationMode;
  vol_regime: VolRegime;
  regime_confidence: ConfidenceTier;
  greek_dominance_primary: GreekDominance;
  greek_pct: Record<string, number>;
  market_personality: MarketPersonality;
  net_gex_direction: string;
  normalized_gex_score: number;
  structural_flip: number;
  structural_flip_distance: number;
  live_flip: number;
  live_flip_distance: number;
  vol_trigger: number;
  vol_trigger_distance: number;
  delta_pressure_score: number;
  delta_pressure_direction: string;
  put_call_skew_regime: SkewRegime;
  flip_pressure: string;
  in_contested_zone: boolean;
  gamma_trap_active: boolean;
  gamma_trap_strike?: number;
  level_confidence: ConfidenceTier;
  level_confidence_reason: string;
  macro_event_flag?: string;
  nearest_pin_strike: number;
  nearest_pin_strength: number;
  nearest_wall_strike: number;
  nearest_wall_type: string;
  nearest_wall_distance: number;
  expected_move_upper: number;
  expected_move_lower: number;
}

// PROVIDER HEALTH
export interface ProviderStatus {
  provider: Provider;
  is_healthy: boolean;
  is_active: boolean;
  last_check: string;
  error_count: number;
  rate_used: number;
}
