// SessionContext type for Zustand store (from backend/session_manager.py, see SLICE spec)
import type { Session } from './gex'

export interface SessionContext {
  session: Session
  session_name: string
  session_start: string
  session_end: string
  countdown_seconds: number
}
