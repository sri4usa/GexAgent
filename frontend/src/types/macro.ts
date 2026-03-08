// MacroCalendarState and MacroEvent types for Zustand store (from SLICE spec)
export type MacroImpact = "HIGH" | "MEDIUM" | "LOW"

export interface MacroEvent {
  event: string
  date: string
  time: string
  impact: MacroImpact
}

export interface MacroCalendarState {
  next_event: MacroEvent | null
  minutes_to_event: number | null
  proximity_label: string
  reliability_modifier: string
}
