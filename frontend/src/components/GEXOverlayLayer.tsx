// GEXOverlayLayer: overlays all horizontal lines and contested zone shading on TradingView chart
// Follows SLICE_FRONT.md Section 10.2 exactly
import React from 'react'
import type { GEXState, KeyLevels, FlipLevels } from '../types/gex'

// Overlay color/style constants (from SLICE)
export const OVERLAY = {
  structural_flip:              { color: '#888888', lineWidth: 2, lineStyle: 2 },  // dashed
  live_flip:                    { color: '#F59E0B', lineWidth: 2, lineStyle: 0 },  // solid
  vol_trigger:                  { color: '#8B5CF6', lineWidth: 1, lineStyle: 3 },  // dotted
  primary_call_wall_above_flip: { color: '#EF4444', lineWidth: 2, lineStyle: 0 },
  primary_call_wall_below_flip: { color: '#9CA3AF', lineWidth: 2, lineStyle: 0 },
  primary_put_wall_above_flip:  { color: '#22C55E', lineWidth: 2, lineStyle: 0 },
  primary_put_wall_below_flip:  { color: '#EF4444', lineWidth: 2, lineStyle: 0 },
  secondary_wall:               { opacity: 0.6, lineStyle: 2 },   // inherit color, dashed
  gamma_pin:                    { color: '#3B82F6', lineWidth: 2, lineStyle: 2 },
  zero_dte_pin:                 { color: '#06B6D4', lineWidth: 2, lineStyle: 2 },
  expected_move:                { color: '#A78BFA', lineWidth: 1, lineStyle: 3 },
}

// Color logic for call/put walls
export function callWallColor(spot: number, liveFlip: number, isAboveFlip: boolean): string {
  return spot > liveFlip ? '#EF4444' : '#9CA3AF'
}
export function putWallColor(spot: number, liveFlip: number): string {
  return spot > liveFlip ? '#22C55E' : '#EF4444'
}

// Pin strength line width (1-4)
export function pinLineWidth(pinStrength: number): number {
  return Math.max(1, Math.min(4, Math.round(pinStrength / 25)))
}

// GEXOverlayLayer is a stub for integration with TradingView Lightweight Charts
// All rendering logic should be implemented in the chart integration layer
const GEXOverlayLayer: React.FC<{ gex: GEXState }> = () => null
export default GEXOverlayLayer
