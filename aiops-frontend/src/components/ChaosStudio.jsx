import React, { useState, useRef, useEffect } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { sound } from '../utils/audio'
import { api } from '../hooks/useApi'

export function ChaosStudio({ onInject, onReset }) {
  const [loading, setLoading] = useState(false)
  const [demoStep, setDemoStep] = useState(null)
  const [gameDayReport, setGameDayReport] = useState(null)
  const demoTimersRef = useRef([])

  const clearDemoTimers = () => {
    demoTimersRef.current.forEach((id) => clearTimeout(id))
    demoTimersRef.current = []
  }

  useEffect(() => {
    return () => clearDemoTimers()
  }, [])

  const handleChaos = async (scenario) => {
    sound.alert()
    setLoading(true)
    try {
      const data = await api.injectChaos(scenario)
      if (!data.anomalies_triggered?.length) throw Error('No alerts returned')
      setDemoStep(
        data.simulated
          ? 'Example injection only · no stored anomalies confirmed'
          : null,
      )
      if (onInject) onInject(scenario, data)
    } catch (e) {
      setDemoStep('Injection failed · ' + e.message)
    } finally {
      setLoading(false)
    }
  }

  const handleInteractiveDemo = async () => {
    clearDemoTimers()
    sound.whoosh()
    setLoading(true)
    setDemoStep('1/4 · Injecting a simulated payment pool fault…')
    try {
      const injection = await api.injectChaos('db_pool_exhaustion')
      const anomalies = injection.anomalies_triggered || []
      if (!anomalies.length)
        throw Error('No alerts returned. Check the service registry.')
      setDemoStep(
        '2/4 · ' +
          anomalies.length +
          ' simulated alerts. Checking diagnostics…',
      )
      const health = await api
        .getServiceHealth('payment-service')
        .catch(() => null)
      setDemoStep('3/4 · Correlating alerts…')
      const data = await api.runCorrelation()
      const first = data.incidents?.[0]
      const source =
        data.simulated || injection.simulated ? 'Sample result' : 'Correlation'
      const confidence =
        first?.confidence == null
          ? ''
          : ' · ' + Math.round(first.confidence * 100) + '%'
      setDemoStep(
        first
          ? '4/4 · ' +
              source +
              ': ' +
              first.root_cause_service +
              confidence +
              ' · gRPC ' +
              (health?.status || 'unavailable')
          : '4/4 · No new incident detected',
      )
      if (first) sound.success()
      onInject?.('db_pool_exhaustion', data)
      demoTimersRef.current.push(setTimeout(() => setDemoStep(null), 9000))
    } catch (e) {
      setDemoStep('Demo stopped · ' + e.message)
    } finally {
      setLoading(false)
    }
  }

  const handleGameDayDrill = async () => {
    sound.whoosh()
    setLoading(true)
    setDemoStep('Running 4-Stage Automated Chaos GameDay Drill...')
    try {
      const report = await api.runChaosGameDay(
        'db_pool_exhaustion',
        'payment-service',
      )
      sound.success()
      setGameDayReport(report)
      setDemoStep(null)
      if (onInject) onInject('db_pool_exhaustion', report)
    } catch (e) {
      setGameDayReport(null)
      setDemoStep('GameDay unavailable · ' + e.message)
    } finally {
      setLoading(false)
    }
  }

  const handleReset = async () => {
    if (
      !window.confirm(
        'Clear all uncorrelated anomalies in the connected training database?',
      )
    )
      return
    clearDemoTimers()
    setDemoStep(null)
    setGameDayReport(null)
    try {
      const reset = await api.injectChaos('reset')
      if (reset.simulated) throw Error('Database reset unconfirmed')
      sound.success()
      if (onReset) onReset()
    } catch (e) {
      setDemoStep('Reset failed · ' + e.message)
    }
  }

  return (
    <div className="chaos-studio-container">
      <div className="chaos-studio-toolbar sota-3d-toolbar">
        <div className="chaos-label">
          <span className="pulse-icon">⚡</span>
          <b>CHAOS STUDIO</b>
        </div>
        <div className="chaos-btn-group">
          <motion.button
            whileHover={{ scale: 1.03, y: -1 }}
            whileTap={{ scale: 0.97 }}
            className="chaos-btn primary"
            style={{
              background: 'linear-gradient(135deg, #3b82f6, #8b5cf6)',
              color: '#fff',
              fontWeight: 600,
            }}
            onClick={handleInteractiveDemo}
            disabled={loading}
          >
            🎯 1-Click Live Demo
          </motion.button>
          <motion.button
            whileHover={{ scale: 1.03, y: -1 }}
            whileTap={{ scale: 0.97 }}
            className="chaos-btn gameday-btn"
            onClick={handleGameDayDrill}
            disabled={loading}
          >
            🚀 4-Stage GameDay Drill
          </motion.button>
          <motion.button
            whileHover={{ scale: 1.02, y: -1 }}
            whileTap={{ scale: 0.98 }}
            className="chaos-btn danger"
            onClick={() => handleChaos('db_pool_exhaustion')}
            disabled={loading}
          >
            💥 DB Pool (Payment)
          </motion.button>
          <motion.button
            whileHover={{ scale: 1.02, y: -1 }}
            whileTap={{ scale: 0.98 }}
            className="chaos-btn warning"
            onClick={() => handleChaos('memory_leak')}
            disabled={loading}
          >
            🧠 Memory Leak (Auth)
          </motion.button>
          <motion.button
            whileHover={{ scale: 1.02, y: -1 }}
            whileTap={{ scale: 0.98 }}
            className="chaos-btn caution"
            onClick={() => handleChaos('cpu_spike')}
            disabled={loading}
          >
            🔥 CPU Spike (Inventory)
          </motion.button>
          <motion.button
            whileHover={{ scale: 1.02 }}
            whileTap={{ scale: 0.98 }}
            className="chaos-btn reset"
            onClick={handleReset}
            disabled={loading}
          >
            🛡️ Auto-Heal & Reset
          </motion.button>
        </div>

        <AnimatePresence>
          {demoStep && (
            <motion.div
              className="chaos-demo-status"
              initial={{ opacity: 0, x: 10 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: -10 }}
            >
              ▶ {demoStep}
            </motion.div>
          )}
        </AnimatePresence>
      </div>

      {/* Neat Collapsible 4-Stage GameDay Result HUD Strip */}
      <AnimatePresence>
        {gameDayReport && (
          <motion.div
            className="gameday-hud-strip"
            initial={{ opacity: 0, height: 0, y: -8 }}
            animate={{ opacity: 1, height: 'auto', y: 0 }}
            exit={{ opacity: 0, height: 0, y: -8 }}
            transition={{ type: 'spring', stiffness: 300, damping: 26 }}
          >
            <div className="gameday-hud-left">
              <span className="sota-pill-badge emerald">
                GAMEDAY SIMULATION
              </span>
              <b>Root Isolated: {gameDayReport.isolated_root_service}</b>
              <span className="gameday-trace-chip">
                OTel Bottleneck:{' '}
                {gameDayReport.trace_critical_path?.bottleneck_operation?.slice(
                  0,
                  44,
                )}
                ...
              </span>
            </div>
            <div className="gameday-hud-metrics">
              <div className="gd-stat">
                <small>MTTD</small>
                <b>{Number(gameDayReport.mttd_ms).toFixed(2)}ms</b>
              </div>
              <div className="gd-stat">
                <small>MTTI</small>
                <b>{Number(gameDayReport.mtti_ms).toFixed(2)}ms</b>
              </div>
              <div className="gd-stat">
                <small>MTTR</small>
                <b className="text-emerald">
                  {Number(gameDayReport.mttr_ms).toFixed(2)}ms
                </b>
              </div>
              <div className="gd-stat">
                <small>CANARY GATE</small>
                <b className="text-cyan">
                  {gameDayReport.canary_remediation?.canary_status ||
                    'Not reported'}
                </b>
              </div>
              <button
                className="gd-close-btn"
                onClick={() => setGameDayReport(null)}
                title="Dismiss HUD"
              >
                ✕
              </button>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}
