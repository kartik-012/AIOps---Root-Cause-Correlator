import React, { useState } from 'react'
import { Panel } from './Panel'
import { api } from '../hooks/useApi'
import { sound } from '../utils/audio'

export function CounterfactualPanel({ activeIncident, onSimulationComplete }) {
  const [metricCap, setMetricCap] = useState(1.0)
  const [selectedMetric, setMetricType] = useState('')
  const metrics = [
    ...new Set([
      'connection_pool',
      ...(activeIncident?.anomalies || [])
        .map((row) => row.metric_type)
        .filter(Boolean),
    ]),
  ]
  const metricType =
    selectedMetric ||
    activeIncident?.anomalies?.find(
      (a) => a.service_id === activeIncident.root_cause_service_id,
    )?.metric_type ||
    'connection_pool'
  const [error, setError] = useState('')
  const [simResult, setSimResult] = useState(null)
  const [isSimulating, setIsSimulating] = useState(false)

  const handleSimulate = async () => {
    sound.whoosh()
    setIsSimulating(true)
    setError('')
    setSimResult(null)
    try {
      const incId =
        activeIncident?.id || activeIncident?.incident_id || 'inc-default'
      const rootSvc =
        activeIncident?.root_cause_service_name ||
        activeIncident?.root_cause_service ||
        'payment'

      let result
      try {
        if (activeIncident?.simulated) throw Error('Use offline example')
        result = await api.simulateCounterfactual(incId, {
          service: rootSvc,
          metric: metricType,
          capped_at: parseFloat(metricCap),
        })
      } catch (err) {
        if (!activeIncident?.simulated) throw err
        const isCappedLow = parseFloat(metricCap) <= 2.0
        result = {
          example: true,
          would_cascade: !isCappedLow,
          original_affected_services: [
            'payment-service',
            'order-service',
            'api-gateway',
          ],
          simulated_affected_services: isCappedLow
            ? ['payment-service (isolated)']
            : ['payment-service', 'order-service', 'api-gateway'],
        }
      }
      setSimResult(result)
      sound.success()
      if (onSimulationComplete) onSimulationComplete(result)
    } catch (e) {
      setError('Simulation unavailable. Check the backend connection.')
    } finally {
      setIsSimulating(false)
    }
  }

  return (
    <Panel className="counterfactual-panel">
      <div className="section-head">
        <div>
          <span className="eyebrow">WHAT-IF ENGINE</span>
          <h2>Counterfactual cascade simulation</h2>
        </div>
      </div>

      <div className="cf-body">
        <p className="cf-intro">
          Test hypothesis: If{' '}
          <strong>
            {activeIncident?.root_cause_service_name || 'root service'}
          </strong>{' '}
          was throttled / capped, would the upstream cascade be prevented?
        </p>

        <div className="cf-controls">
          <div className="control-group">
            <label htmlFor="metric-cap">TARGET METRIC CAP (Z-SCORE)</label>
            <select
              aria-label="Target metric"
              value={metricType}
              disabled={isSimulating}
              onChange={(e) => {
                setMetricType(e.target.value)
                setSimResult(null)
              }}
            >
              {metrics.map((m) => (
                <option key={m} value={m}>
                  {m.replaceAll('_', ' ')}
                </option>
              ))}
            </select>
            <div className="slider-row">
              <input
                type="range"
                id="metric-cap"
                disabled={isSimulating}
                min="0.5"
                max="5.0"
                step="0.5"
                value={metricCap}
                onChange={(e) => {
                  setMetricCap(e.target.value)
                  setSimResult(null)
                }}
              />
              <span className="slider-val">{metricCap}σ</span>
            </div>
          </div>

          <button
            className="cf-btn"
            onClick={handleSimulate}
            disabled={isSimulating}
          >
            {isSimulating ? 'Simulating...' : 'Run Re-Simulation ⚡'}
          </button>
        </div>

        {error && <p role="alert">{error}</p>}
        {simResult?.example && <p>Offline example · simple threshold model</p>}
        {simResult && (
          <div
            className={`cf-result-card ${simResult.would_cascade ? 'failed-cascade' : 'prevented-cascade'}`}
          >
            <div className="cf-result-header">
              <b>
                {simResult.would_cascade
                  ? '⚠️ Cascade Still Occurs'
                  : '✓ Cascade Fully Prevented'}
              </b>
              <small>
                {simResult.simulated_affected_services.length} services affected
              </small>
            </div>
            <div className="cf-result-details">
              <span>
                Original Cascade:{' '}
                {simResult.original_affected_services.join(' → ') || 'None'}
              </span>
              <span>
                Simulated State:{' '}
                {simResult.simulated_affected_services.join(' → ') ||
                  'Isolated & Healthy'}
              </span>
            </div>
          </div>
        )}
      </div>
    </Panel>
  )
}
