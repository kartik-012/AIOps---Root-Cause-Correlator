import React, { useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { api } from '../hooks/useApi'
import { sound } from '../utils/audio'

export function EvaluationModal({ isOpen, onClose }) {
  const [metrics, setMetrics] = useState(null)
  const [scaleMetrics, setScaleMetrics] = useState(null)
  const [loading, setLoading] = useState(false)
  const [loadingScale, setLoadingScale] = useState(false)

  const [stress, setStress] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const runBenchmark = async () => {
    sound.whoosh()
    setError('')
    setLoading(true)
    try {
      const data = await api.runEvaluationScenarios()
      sound.success()
      setMetrics(data)
    } catch (e) {
      setMetrics(null)
      setError('No results received. Check the API and retry. ' + e.message)
    } finally {
      setLoading(false)
    }
  }

  const run100NodeBenchmark = async () => {
    sound.whoosh()
    setError('')
    setLoadingScale(true)
    try {
      const data = await api.run100NodeScalabilityBenchmark(100, 10)
      sound.success()
      setScaleMetrics(data)
    } catch (e) {
      setScaleMetrics(null)
      setError('No results received. Check the API and retry. ' + e.message)
    } finally {
      setLoadingScale(false)
    }
  }

  if (!isOpen) return null

  return (
    <div className="modal-overlay" onClick={onClose}>
      <motion.div
        className="modal-content sota-modal-3d"
        onClick={(e) => e.stopPropagation()}
        initial={{ opacity: 0, scale: 0.92, y: 20, rotateX: 6 }}
        animate={{ opacity: 1, scale: 1, y: 0, rotateX: 0 }}
        exit={{ opacity: 0, scale: 0.94, y: 12 }}
        transition={{ type: 'spring', stiffness: 300, damping: 25 }}
      >
        <div className="modal-header">
          <div>
            <span className="eyebrow">
              GROUND-TRUTH & SCALABILITY VERIFICATION
            </span>
            <h2>
              Synthetic Scenario Suite (30 Scenarios) & 100-Node DAG Benchmark
            </h2>
          </div>
          <button className="close-btn" onClick={onClose}>
            ✕
          </button>
        </div>

        <div className="modal-body">
          {error && <p role="alert">{error}</p>}
          <p className="modal-desc">
            Executes 30 ground-truth injected failure scenarios (single-root,
            multi-root separation, converging cascades, and false-positive
            pgvector suppression) with 95% Wilson score confidence intervals and
            100-node DAG stress testing.
          </p>

          <div className="sota-bench-btn-row">
            <motion.button
              whileHover={{ scale: 1.02, y: -1 }}
              whileTap={{ scale: 0.98 }}
              className="run-bench-btn"
              onClick={runBenchmark}
              disabled={loading}
            >
              {loading
                ? 'Executing 30 Scenarios...'
                : '🚀 Run 30-Scenario Benchmark Suite'}
            </motion.button>

            <motion.button
              whileHover={{ scale: 1.02, y: -1 }}
              whileTap={{ scale: 0.98 }}
              className="run-scale-btn"
              onClick={run100NodeBenchmark}
              disabled={loadingScale}
            >
              {loadingScale
                ? 'Stress Testing 100-Node DAG...'
                : '⚡ Run 100-Node DAG Latency Benchmark'}
            </motion.button>
          </div>

          <button
            className="run-scale-btn"
            disabled={busy}
            onClick={async () => {
              setBusy(true)
              setError('')
              setStress(null)
              try {
                setStress(await api.runGeneratedCascades())
              } catch (e) {
                setError('Generated benchmark unavailable · ' + e.message)
              } finally {
                setBusy(false)
              }
            }}
          >
            {busy ? 'Running generated cases…' : 'Run 100 generated cascades'}
          </button>
          {stress && (
            <details className="stress">
              <summary>
                Generated · {stress.passed}/{stress.total} passed · Top 1{' '}
                {(stress.top1 * 100).toFixed(1)}% · Baseline{' '}
                {(stress.baseline * 100).toFixed(1)}% · p95 {stress.p95_ms} ms
              </summary>
              <p>
                Seed {stress.seed} · synthetic single-origin graphs. These
                results are separate from the curated 30-case suite.
              </p>
              {stress.cases.map((row) => (
                <p key={row.scenario_id}>
                  {row.passed ? 'Pass' : 'Fail'} · {row.name} · {row.message}
                </p>
              ))}
            </details>
          )}
          <AnimatePresence>
            {metrics && (
              <motion.div
                className="benchmark-grid"
                initial={{ opacity: 0, y: 12 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.35 }}
              >
                {[
                  {
                    label: 'TOP-1 · SINGLE ROOT (95% CI)',
                    val: `${(metrics.top1_accuracy * 100).toFixed(1)}%`,
                    sub: metrics.top1_confidence_interval_95
                      ? `CI: [${(metrics.top1_confidence_interval_95[0] * 100).toFixed(1)}%, ${(
                          metrics.top1_confidence_interval_95[1] * 100
                        ).toFixed(1)}%]`
                      : 'Interval unavailable',
                  },
                  {
                    label: 'TOP-3 · SINGLE ROOT',
                    val: `${(metrics.top3_accuracy * 100).toFixed(1)}%`,
                    sub: `${metrics.passed}/${metrics.total_scenarios} Ground-Truth Scenarios`,
                  },
                  {
                    label: 'MULTI-ROOT SEPARATION',
                    val: `${(metrics.multi_incident_separation_accuracy * 100).toFixed(1)}%`,
                    sub: 'Disjoint & Converging Cascades',
                  },
                  {
                    label: 'SUPPRESSION F1 SCORE',
                    val:
                      metrics.suppression_f1 == null
                        ? '—'
                        : `${(metrics.suppression_f1 * 100).toFixed(1)}%`,
                    sub: `TP:${metrics.suppression_tp} TN:${metrics.suppression_tn} FP:${metrics.suppression_fp} FN:${metrics.suppression_fn}`,
                  },
                  {
                    label: 'PIPELINE P50 / P95 / P99',
                    val: `${metrics.p95_pipeline_latency_ms ?? '—'}ms`,
                    sub: `p50: ${metrics.p50_pipeline_latency_ms ?? '—'}ms · p99: ${metrics.p99_pipeline_latency_ms ?? '—'}ms`,
                  },
                  {
                    label: 'VS IMPACT-WEIGHTED BASELINE',
                    val:
                      metrics.naive_baseline_accuracy == null
                        ? '—'
                        : (
                            (metrics.top1_accuracy -
                              metrics.naive_baseline_accuracy) *
                            100
                          ).toFixed(1) + ' pp',
                    sub:
                      metrics.naive_baseline_accuracy == null
                        ? 'Baseline unavailable'
                        : `Graph ${Math.round(metrics.top1_accuracy * 100)}% vs baseline ${Math.round(metrics.naive_baseline_accuracy * 100)}%`,
                  },
                ].map((card, i) => (
                  <motion.div
                    key={card.label}
                    className="metric-card sota-metric-card"
                    initial={{ opacity: 0, y: 10 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ delay: i * 0.05 }}
                    whileHover={{ scale: 1.025, y: -2 }}
                  >
                    <small>{card.label}</small>
                    <b>{card.val}</b>
                    <span className="sota-metric-sub">{card.sub}</span>
                  </motion.div>
                ))}
              </motion.div>
            )}

            {scaleMetrics && (
              <motion.div
                className="sota-scale-banner"
                initial={{ opacity: 0, y: 12 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.35 }}
              >
                <div className="sota-scale-left">
                  <span
                    className={
                      'sota-pill-badge ' +
                      (scaleMetrics.p99_latency_ms < 800 ? 'emerald' : 'danger')
                    }
                  >
                    {scaleMetrics.p99_latency_ms < 800
                      ? 'p99 below 800 ms'
                      : 'p99 target missed'}{' '}
                    · {scaleMetrics.iterations} runs
                  </span>
                  <h4>
                    {scaleMetrics.num_nodes} Microservices ·{' '}
                    {scaleMetrics.num_edges ?? '—'} Directed Dependencies
                  </h4>
                </div>
                <div className="sota-scale-stats">
                  <div>
                    <small>P50 LATENCY</small>
                    <b>{scaleMetrics.p50_latency_ms}ms</b>
                  </div>
                  <div>
                    <small>P95 LATENCY</small>
                    <b className="text-emerald">
                      {scaleMetrics.p95_latency_ms}ms
                    </b>
                  </div>
                  <div>
                    <small>P99 LATENCY</small>
                    <b className="text-cyan">{scaleMetrics.p99_latency_ms}ms</b>
                  </div>
                </div>
              </motion.div>
            )}
          </AnimatePresence>
        </div>
      </motion.div>
    </div>
  )
}
