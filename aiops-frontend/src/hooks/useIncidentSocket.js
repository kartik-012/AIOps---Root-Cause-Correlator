import { useState, useEffect, useRef, useCallback } from 'react'

/**
 * Custom hook connecting to backend WebSocket /api/v1/ws/incidents.
 * Receives live telemetry anomalies, incident correlations, and blast radius updates.
 */
export function useIncidentSocket(onEvent) {
  const [isConnected, setIsConnected] = useState(false)
  const [lastEvent, setLastEvent] = useState(null)
  const wsRef = useRef(null)
  const reconnectTimeoutRef = useRef(null)
  const isUnmountedRef = useRef(false)
  const onEventRef = useRef(onEvent)

  useEffect(() => {
    onEventRef.current = onEvent
  }, [onEvent])

  const connect = useCallback(() => {
    if (isUnmountedRef.current) return
    if (reconnectTimeoutRef.current) {
      clearTimeout(reconnectTimeoutRef.current)
      reconnectTimeoutRef.current = null
    }
    let wsUrl
    if (import.meta.env.VITE_WS_URL) {
      wsUrl = `${import.meta.env.VITE_WS_URL.replace(/\/$/, '')}/api/v1/ws/incidents`
    } else if (import.meta.env.VITE_API_URL) {
      const apiUrl = new URL(import.meta.env.VITE_API_URL)
      const wsProtocol = apiUrl.protocol === 'https:' ? 'wss:' : 'ws:'
      wsUrl = `${wsProtocol}//${apiUrl.host}/api/v1/ws/incidents`
    } else {
      const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
      const host = window.location.host
      wsUrl = `${protocol}//${host}/api/v1/ws/incidents`
    }

    try {
      const ws = new WebSocket(wsUrl)
      wsRef.current = ws

      ws.onopen = () => {
        setIsConnected(true)
        console.log('[WebSocket] Connected to incident streaming channel')
      }

      ws.onmessage = (event) => {
        try {
          const payload = JSON.parse(event.data)
          setLastEvent(payload)
          if (onEventRef.current) onEventRef.current(payload)
        } catch (err) {
          console.error('[WebSocket] Failed to parse message:', err)
        }
      }

      ws.onclose = () => {
        if (wsRef.current !== ws) return
        setIsConnected(false)
        if (!isUnmountedRef.current) {
          console.log('[WebSocket] Disconnected, attempting reconnect in 3s...')
          reconnectTimeoutRef.current = setTimeout(connect, 3000)
        }
      }

      ws.onerror = (err) => {
        console.warn('[WebSocket] Connection error:', err)
        ws.close()
      }
    } catch (e) {
      console.warn('[WebSocket] Init error:', e)
      if (!isUnmountedRef.current) {
        reconnectTimeoutRef.current = setTimeout(connect, 3000)
      }
    }
  }, [])

  useEffect(() => {
    isUnmountedRef.current = false
    connect()
    return () => {
      isUnmountedRef.current = true
      if (reconnectTimeoutRef.current) {
        clearTimeout(reconnectTimeoutRef.current)
        reconnectTimeoutRef.current = null
      }
      if (wsRef.current) {
        wsRef.current.close()
        wsRef.current = null
      }
    }
  }, [connect])

  const send = useCallback((data) => {
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send(typeof data === 'string' ? data : JSON.stringify(data))
    }
  }, [])

  return { isConnected, lastEvent, send }
}
