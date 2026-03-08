# CONTEXT SLICE — FRONT AGENT
## What this agent needs to know from GEX_Tool_Master_Context_v1.3

---

## Your Domain

You are building the React frontend. You display GEX data — you never compute it. Every number, every level, every label comes from the backend API or WebSocket. If you find yourself doing arithmetic on price data or determining a vol regime from raw values, stop — request those values from the API instead.

Your hardest responsibility is the **GEX chart overlay** — painting flip levels, walls, the contested zone, and void zones onto a live TradingView chart that updates every 30–60 seconds without flicker. Get that right and the rest follows.

---

## Section 10 — Component Hierarchy (Your Build Target)

```
App
├── InstrumentSelector             ← SPY / SPX / QQQ / IWM tabs
├── SessionIndicator               ← session name + countdown
├── MacroEventBanner               ← prominent red banner if event < 2hr
├── OpExCalendar                   ← days-to-OpEx widget + week flag
│
├── MainChart
│   ├── TradingViewChart           ← price candles OHLCV (Lightweight Charts)
│   ├── GEXOverlayLayer            ← all horizontal lines + contested zone shading
│   ├── ContestedZoneShading       ← amber fill between structural + live flip
│   ├── ExpectedMoveBounds         ← subtle purple dashed upper/lower
│   └── TimeframeSelector          ← 1m / 5m / 15m
│
├── SidePanel
│   ├── NetGEXGauge                ← long/short gauge + Z-score + confidence badge
│   ├── FlipLevelPanel
│   │   ├── StructuralFlip
│   │   ├── LiveFlip
│   │   ├── VolatilityTrigger
│   │   └── ConvictionGap
│   ├── LevelLadderPanel           ← next 5 up / next 5 down from spot
│   ├── KeyLevelsPanel             ← Call/Put walls P/S/T, GammaPin + strength
│   └── EnvironmentPanel
│       ├── VolRegimeBadge
│       ├── GreekDominanceBar      ← Gamma / Vanna / Charm %
│       ├── PersonalityBadge       ← Market Personality Tag
│       ├── SkewPanel              ← put/call skew % + RV vs IV spread
│       ├── VannaExposureBar
│       └── MacroEventStatus
│
├── GEXBarChart                    ← strike distribution, multi-expiry toggle
├── DeltaPressurePanel             ← cumulative flow score + directional indicator
├── UnusualOIPanel                 ← top anomaly strikes table
├── ModeSelector                   ← A / B / C + sub-parameters
├── CrossInstrumentPanel           ← agreement score 0-4 + divergence implication
└── AlertPanel                     ← real-time alert stream from /ws/alerts
```

---

## TypeScript Types (mirror data_contracts.py exactly)

Define in `src/types/gex.ts`:

```typescript
export type Session = "pre_market" | "morning" | "mid" | "power_hour" | "after_hours"
export type CalculationMode = "A" | "B" | "C"
export type VolRegime = "CALM" | "EXPANDING" | "STRESSED" | "COLLAPSING" | "PINNED"
export type MarketPersonality =
  | "SQUEEZE_POTENTIAL" | "GAMMA_MAGNET" | "LIQUIDITY_VOID" | "VANNA_DRIFT" | "STANDARD"
export type ConfidenceTier = "HIGH" | "MEDIUM" | "LOW"
export type SkewRegime =
  | "ELEVATED" | "HIGH_NORMAL" | "BALANCED" | "CALL_BIAS" | "EXTREME_CALL_BIAS"

export interface FlipLevels {
  structural_flip:       number
  live_flip:             number
  vol_trigger:           number
  contested_zone_low:    number
  contested_zone_high:   number
  conviction_gap:        number
  flip_pressure:         "LOW" | "MEDIUM" | "HIGH"
}

export interface LevelItem {
  level_type:    string    // "call_wall_primary", "put_wall_secondary", "live_flip", etc.
  price:         number
  distance_pts:  number    // positive = above spot, negative = below
  distance_pct:  number
  gex_weight:    number
  confidence:    ConfidenceTier
  void_before:   boolean   // void zone between spot and this level
}

export interface KeyLevels {
  primary_call_wall:    number
  secondary_call_wall:  number | null
  tertiary_call_wall:   number | null
  primary_put_wall:     number
  secondary_put_wall:   number | null
  tertiary_put_wall:    number | null
  gamma_pin:            number
  pin_strength:         number        // 0–100
  void_zones:           [number, number][]  // [low, high] pairs
}

export interface GEXBarChartStrike {
  strike:    number
  expiry:    string
  call_gex:  number
  put_gex:   number
  net_gex:   number
  is_0dte:   boolean
  is_spxw:   boolean
}

export interface GEXState {
  ticker:               string
  spot:                 number
  computed_at:          string
  session:              Session
  mode:                 CalculationMode
  provider:             string
  net_gex:              number
  normalized_gex_score: number
  bar_chart:            { ticker: string; strikes: GEXBarChartStrike[]; expiry_filter: string }
  flip_levels:          FlipLevels
  key_levels:           KeyLevels
  level_ladder:         LevelItem[]
  vol_regime:           VolRegime
  regime_confidence:    ConfidenceTier
  greek_dominance:      { gamma: number; vanna: number; charm: number }
  market_personality:   MarketPersonality
  vanna_gex_ratio:      number
  vanna_exposure:       number
  charm_exposure:       number
  put_call_skew_pct:    number
  skew_regime:          SkewRegime
  rv_iv_spread:         number
  delta_pressure_score: number
  delta_pressure_direction: "bullish" | "bearish" | "neutral"
  flip_pressure:        "LOW" | "MEDIUM" | "HIGH"
  level_confidence:     ConfidenceTier
  confidence_factors:   Record<string, string>
  macro_event_flag:     string | null
  macro_event_minutes:  number | null
  opex_days:            number
  opex_week:            boolean
  was_published:        boolean
}

export interface Alert {
  alert_id:     string
  ticker:       string
  alert_type:   string
  color:        string
  priority:     string
  message:      string
  triggered_at: string
  context:      Record<string, unknown>
}
```

---

## Zustand Store

```typescript
// src/store/gexStore.ts
import { create } from 'zustand'

interface GEXStore {
  activeInstrument: string
  gexStates:        Record<string, GEXState>
  sessionContext:   SessionContext | null
  macroCalendar:    MacroCalendarState | null
  alerts:           Alert[]
  isConnected:      Record<string, boolean>   // per ticker

  setActiveInstrument: (ticker: string) => void
  updateGEXState:      (ticker: string, state: GEXState) => void
  addAlert:            (alert: Alert) => void
  setSessionContext:   (ctx: SessionContext) => void
  setMacroCalendar:    (cal: MacroCalendarState) => void
}

export const useGEXStore = create<GEXStore>((set) => ({
  activeInstrument: "SPY",
  gexStates: {},
  sessionContext: null,
  macroCalendar: null,
  alerts: [],
  isConnected: {},

  setActiveInstrument: (ticker) => set({ activeInstrument: ticker }),
  updateGEXState: (ticker, state) =>
    set((s) => ({ gexStates: { ...s.gexStates, [ticker]: state } })),
  addAlert: (alert) =>
    set((s) => ({ alerts: [alert, ...s.alerts].slice(0, 100) })),  // keep last 100
  setSessionContext: (ctx) => set({ sessionContext: ctx }),
  setMacroCalendar: (cal) => set({ macroCalendar: cal }),
}))
```

---

## WebSocket Hook

```typescript
// src/hooks/useGEXStream.ts
export function useGEXStream(ticker: string) {
  const updateGEXState = useGEXStore((s) => s.updateGEXState)
  const [isConnected, setIsConnected] = useState(false)
  const wsRef = useRef<WebSocket | null>(null)
  const retryRef = useRef<number>(0)

  useEffect(() => {
    function connect() {
      const ws = new WebSocket(`ws://localhost:8000/ws/stream/${ticker}`)

      ws.onopen = () => {
        setIsConnected(true)
        retryRef.current = 0
      }
      ws.onmessage = (e) => {
        if (e.data === '{"type":"ping"}') return
        const state: GEXState = JSON.parse(e.data)
        updateGEXState(ticker, state)
      }
      ws.onclose = () => {
        setIsConnected(false)
        // Exponential backoff: 1s, 2s, 4s, 8s, max 30s
        const delay = Math.min(1000 * 2 ** retryRef.current, 30000)
        retryRef.current++
        setTimeout(connect, delay)
      }
      wsRef.current = ws
    }

    connect()
    return () => wsRef.current?.close()
  }, [ticker])

  return { isConnected }
}
```

---

## Section 10.2 — Chart Overlay Design (GEXOverlayLayer)

This is the most complex component. Use TradingView Lightweight Charts `createPriceLine()` for all horizontal levels.

```typescript
// Overlay colors — apply exactly as specified in master doc
const OVERLAY = {
  structural_flip:              { color: "#888888", lineWidth: 2, lineStyle: 2 },  // dashed
  live_flip:                    { color: "#F59E0B", lineWidth: 2, lineStyle: 0 },  // solid
  vol_trigger:                  { color: "#8B5CF6", lineWidth: 1, lineStyle: 3 },  // dotted
  primary_call_wall_above_flip: { color: "#EF4444", lineWidth: 2, lineStyle: 0 },
  primary_call_wall_below_flip: { color: "#9CA3AF", lineWidth: 2, lineStyle: 0 },
  primary_put_wall_above_flip:  { color: "#22C55E", lineWidth: 2, lineStyle: 0 },
  primary_put_wall_below_flip:  { color: "#EF4444", lineWidth: 2, lineStyle: 0 },
  secondary_wall:               { opacity: 0.6, lineStyle: 2 },   // inherit color, dashed
  gamma_pin:                    { color: "#3B82F6", lineWidth: 2, lineStyle: 2 },
  zero_dte_pin:                 { color: "#06B6D4", lineWidth: 2, lineStyle: 2 },
  expected_move:                { color: "#A78BFA", lineWidth: 1, lineStyle: 3 },
}

// Color logic for call/put walls depends on spot vs live_flip:
function callWallColor(spot: number, livFlip: number, isAboveFlip: boolean): string {
  return spot > livFlip
    ? "#EF4444"   // above flip: call wall is ceiling → red
    : "#9CA3AF"   // below flip: call wall is distant → grey
}

function putWallColor(spot: number, liveFlip: number): string {
  return spot > liveFlip
    ? "#22C55E"   // above flip: put wall is cushion → green
    : "#EF4444"   // below flip: put wall is accelerator → red
}
```

**Contested Zone Shading:** Use a custom series or SVG overlay — Lightweight Charts does not natively support horizontal band fills. Use `createSeriesMarker()` or overlay a positioned `<div>` aligned to the chart Y-axis.

**Void Zone Shading:** Render as background bands on the GEX bar chart (recharts `ReferenceArea`), and as subtle grey fills on the price chart between identified void zones.

**Pin strength on gamma pin:** Scale `lineWidth` from 1–4 based on `pin_strength / 25`. At 100 strength → lineWidth 4.

---

## Section 10.1 — Level Ladder Panel

The most-referenced panel during live trading. Display with clarity and density.

```typescript
// LevelLadderPanel.tsx layout:
//
// ┌─────────────────────────────────────────────┐
// │ Level Type          Price  Dist   Conf   Void│
// ├─────────────────────────────────────────────┤
// │ Call Wall (2°)      594.0  +3.25  MED         │
// │ Call Wall (1°)      592.0  +1.25  HIGH        │
// │ Live Flip           591.5  +0.75  HIGH        │
// ├── SPOT: 590.75 ─────────────────────────────┤
// │ Put Wall (1°)       589.0  -1.75  HIGH   ⚡  │
// │ Put Wall (2°)       586.0  -4.75  MED         │
// └─────────────────────────────────────────────┘
//
// ⚡ VOID = void zone between spot and this level
// Confidence badge: GREEN=HIGH, AMBER=MEDIUM, RED=LOW
// Sort: nearest to farthest from spot in each direction

// Data source: state.level_ladder (sorted list from API)
// level_ladder is pre-sorted: index 0 = nearest above spot, etc.
// Negative distance_pts = below spot

function LevelLadderPanel({ state }: { state: GEXState }) {
  const above = state.level_ladder.filter(l => l.distance_pts > 0)
                                  .sort((a, b) => a.distance_pts - b.distance_pts)
  const below = state.level_ladder.filter(l => l.distance_pts <= 0)
                                  .sort((a, b) => b.distance_pts - a.distance_pts)
  // Render: above list (5 max) → spot row → below list (5 max)
}
```

---

## Section 2.4 — Market Personality Badge

```typescript
const PERSONALITY_CONFIG = {
  SQUEEZE_POTENTIAL: { color: "#F59E0B", bg: "#FEF3C7", label: "SQUEEZE POTENTIAL" },
  GAMMA_MAGNET:      { color: "#3B82F6", bg: "#DBEAFE", label: "GAMMA-MAGNET" },
  LIQUIDITY_VOID:    { color: "#EF4444", bg: "#FEE2E2", label: "LIQUIDITY VOID" },
  VANNA_DRIFT:       { color: "#8B5CF6", bg: "#EDE9FE", label: "VANNA DRIFT" },
  STANDARD:          { color: "#6B7280", bg: "#F3F4F6", label: "STANDARD" },
}

function PersonalityBadge({ state }: { state: GEXState }) {
  const config = PERSONALITY_CONFIG[state.market_personality]
  return (
    <div className="flex flex-col gap-1">
      <span className="text-xs text-gray-500">Market Personality</span>
      <div className="rounded px-3 py-1.5 font-bold text-sm"
           style={{ color: config.color, backgroundColor: config.bg }}>
        {config.label}
        <span className="ml-2 font-normal text-xs opacity-70">
          {state.vanna_gex_ratio.toFixed(2)}
        </span>
      </div>
    </div>
  )
}
```

---

## Section 2.3 — Greek Dominance Bar

```typescript
function GreekDominanceBar({ state }: { state: GEXState }) {
  const { gamma, vanna, charm } = state.greek_dominance
  const dominant = gamma >= vanna && gamma >= charm ? "GAMMA DAY — Trust your levels"
                 : vanna >= charm ? "VANNA DAY — Watch vol surface"
                 : "CHARM DAY — 0DTE unwind risk"
  return (
    <div className="space-y-1">
      <div className="text-xs text-gray-500">{dominant}</div>
      <div className="flex gap-1 items-center text-xs">
        <span className="w-12 text-orange-500">Gamma</span>
        <div className="flex-1 bg-gray-200 rounded h-2">
          <div className="bg-orange-500 h-2 rounded"
               style={{ width: `${gamma * 100}%` }} />
        </div>
        <span className="w-8 text-right">{(gamma * 100).toFixed(0)}%</span>
      </div>
      {/* Repeat for vanna (blue) and charm (green) */}
    </div>
  )
}
```

---

## Section 10.3 — Alert Panel Colors

```typescript
const ALERT_COLORS: Record<string, string> = {
  RED:    "bg-red-900 border-red-500 text-red-100",
  ORANGE: "bg-orange-900 border-orange-500 text-orange-100",
  AMBER:  "bg-yellow-900 border-yellow-600 text-yellow-100",
  BLUE:   "bg-blue-900 border-blue-500 text-blue-100",
  YELLOW: "bg-yellow-800 border-yellow-500 text-yellow-50",
  WHITE:  "bg-gray-700 border-gray-400 text-gray-100",
  PURPLE: "bg-purple-900 border-purple-500 text-purple-100",
}
```

---

## Mode Selector (A / B / C)

```typescript
// ModeSelector lets trader override the session suggestion
// Session clock auto-suggests the mode but trader can always override

function ModeSelector({ onModeChange }: { onModeChange: (mode: string, params: object) => void }) {
  return (
    // Mode A: slider for opening_assumption_pct (0–100%, default 50%)
    // Mode B: dropdown for iv_lookback (Open / 30min / 1hr)
    // Mode C: child mode selector (A or B) + "Show 0DTE layer separately" toggle
    // Session suggestion shown: "Suggested: Mode B (mid-session)"
    // Override is just a state variable — no API call needed
    // Mode change fires POST /internal/set-mode/{ticker}/{mode} (scheduler picks it up)
  )
}
```

---

## API Base URLs + Polling

```typescript
const API = "http://localhost:8000/api/v1"
const WS  = "ws://localhost:8000/ws"

// On app startup, fetch initial state for all instruments:
// GET /api/v1/gex/{ticker} × 4 — populate Zustand store
// GET /api/v1/session        — session context
// GET /api/v1/macro-calendar — macro event state
// GET /api/v1/opex-calendar  — opex calendar
// Then connect WebSockets: /ws/stream/SPY, /ws/alerts

// IMPORTANT: After initial load, DO NOT poll REST endpoints.
// All updates come via WebSocket pushes. REST is only for:
// - Initial page load
// - Trade journal CRUD
// - Analytics tab
// - Backtest
```

---

## Key UX Rules from Master Doc

1. **Confidence never hides levels** — LOW confidence = dashed style + red badge + tooltip, not hidden
2. **Mode suggestions are nudges** — always show suggested mode, always let trader override
3. **MacroEventBanner is prominent** — full-width red banner at top when event < 2 hours
4. **Line colors flip automatically** — call/put wall colors change when spot crosses live flip
5. **Pin intensity scales** — gamma pin line width scales with pin_strength score
6. **Void zones get ⚡ indicator** — in level ladder, void zones are flagged, not hidden
7. **Contested zone is shaded** — amber fill between structural and live flip on price chart
8. **Secondary walls are dashed** — primary walls solid, secondary/tertiary dashed + lighter

---

## Tests You Must Write

```
Manual visual checklist (Storybook):
- GEXOverlayLayer: verify line colors flip when crossing live_flip
- LevelLadderPanel: verify nearest levels at top, void zones marked
- PersonalityBadge: verify all 5 states render with correct color
- GreekDominanceBar: verify percentages sum to ~100%
- AlertPanel: new alert appears at top without page reload
- MacroEventBanner: visible when macro_event_minutes < 120, hidden when null

Unit tests (vitest):
- callWallColor() → correct color for spot above/below flip
- LevelLadderPanel sorting → above levels ascending by distance, below descending
- Zustand store: updateGEXState() → correct ticker updated, others unchanged
- useGEXStream: on disconnect → reconnect attempted with backoff
- Alert dedup: same alert_id not added twice to store
```
