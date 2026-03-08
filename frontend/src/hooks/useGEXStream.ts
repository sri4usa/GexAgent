import { useEffect, useRef, useState } from 'react'
import { useGEXStore } from '../store/gexStore'
import type { GEXState } from '../types/gex'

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
