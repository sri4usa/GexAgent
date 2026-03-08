import { create } from 'zustand'
import type {
  GEXState,
  Alert,
  MacroCalendarState,
  SessionContext
} from '../types/gex'

interface GEXStore {
  activeInstrument: string
  gexStates:        Record<string, GEXState>
  sessionContext:   SessionContext | null
  macroCalendar:    MacroCalendarState | null
  alerts:           Alert[]
  isConnected:      Record<string, boolean>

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
