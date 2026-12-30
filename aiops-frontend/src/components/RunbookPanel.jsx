import { useMember } from './Accounts'
import React, { useState, useEffect } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { sound } from '../utils/audio'
import { api } from '../hooks/useApi'
import { AdminGovernanceModal } from './AdminGovernanceModal'

export function RunbookPanel({ incidentDetail, onApprove }) {
  const member = useMember()
  const restricted = member && member.role !== 'admin'
  const [approved, setApproved] = useState(false)
  const [govModalOpen, setGovModalOpen] = useState(false)
  const [canaryState, setCanaryState] = useState(null) // null | 'running' | 'completed'
  const [canaryPhaseText, setCanaryPhaseText] = useState('')
  const [canaryResult, setCanaryResult] = useState(null)
  const [banditActions, setBanditActions] = useState([
    {
      action_id: 'step_1',
      title: 'Scale PgBouncer pool (100 → 250) & drain idle locks',
      posterior_success_prob: 0.942,
      mean_mttr_s: 8.4,
      alpha: 15.0,
      beta: 1.0,
    },
    {
      action_id: 'step_2',
      title: 'Engage gRPC circuit-breaker on checkout retries',
      posterior_success_prob: 0.875,
      mean_mttr_s: 12.1,
      alpha: 7.0,
      beta: 1.0,
    },
    {
      action_id: 'step_3',
      title: 'Rolling pod restart with JVM heap snapshot',
      posterior_success_prob: 0.625,
      mean_mttr_s: 42.0,
      alpha: 5.0,
      beta: 3.0,
    },
  ])

  const rootCauseType = incidentDetail?.root_cause_type || 'db_pool_exhaustion'
  const targetService =
    incidentDetail?.root_cause_service_name || 'payment-service'
  const incidentId = incidentDetail?.id || 'inc-default'

  useEffect(() => {
    let mounted = true
    api
      .getBanditRankedRunbooks(rootCauseType)
      .then((res) => {
        if (mounted && res?.ranked_actions?.length > 0) {
          setBanditActions(res.ranked_actions.slice(0, 3))
        }
      })
      .catch(() => {})
    return () => {
      mounted = false
    }
  }, [rootCauseType])

  const handleCanaryExecute = async () => {
    sound.whoosh()
    setCanaryState('running')
    setCanaryPhaseText('Phase 1/3 · Rolling out 5% Canary Traffic Slice...')

    setApproved(false)
    setCanaryResult(null)
    try {
      const res = await api.executeCanaryRunbook(
        incidentId,
        targetService,
        rootCauseType,
        5,
      )
      setCanaryResult(res)
      setCanaryState('completed')
      if (
        res.plan?.canary_status === 'CANARY_SUCCESS' &&
        res.plan.closed_loop_verified
      ) {
        sound.success()
        setApproved(true)
        onApprove?.()
      }
    } catch (err) {
      setCanaryPhaseText('No verified result · ' + err.message)
      setCanaryState('error')
    }
  }

  return (
    <motion.div
      className="panel runbook sota-3d-panel"
      initial={{ opacity: 0, y: 14 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.4, ease: 'easeOut' }}
    >
      <div className="sota-panel-header">
        <div>
          <span className="eyebrow">
            THOMPSON SAMPLING BANDIT & CANARY GATE
          </span>
          <h2>Autonomous Remediation</h2>
        </div>
        <span className="sota-pill-badge emerald">Beta(α, β) Online RL</span>
      </div>

      {/* Bandit-Ranked Runbook Arms */}
      <div className="bandit-arm-list">
        {banditActions.map((arm, idx) => {
          const pct = Math.round((arm.posterior_success_prob ?? 0.85) * 100)
          return (
            <motion.div
              key={arm.action_id || idx}
              className={`bandit-arm-card ${idx === 0 ? 'top-arm' : ''}`}
              whileHover={{ scale: 1.015, rotateX: 2, y: -2 }}
              transition={{ type: 'spring', stiffness: 360, damping: 24 }}
            >
              <div className="bandit-arm-top">
                <span className="bandit-rank">#{idx + 1}</span>
                <span className="bandit-title">{arm.title}</span>
                <span className="bandit-prob">{pct}% Win</span>
              </div>
              <div className="bandit-bar-track">
                <motion.div
                  className="bandit-bar-fill"
                  initial={{ width: 0 }}
                  animate={{ width: `${pct}%` }}
                  transition={{
                    duration: 0.8,
                    delay: idx * 0.1,
                    ease: 'easeOut',
                  }}
                />
              </div>
              <div className="bandit-meta">
                <span>
                  Posterior Beta({arm.alpha ?? 3}, {arm.beta ?? 1})
                </span>
                <span>Est. MTTR: {arm.mean_mttr_s ?? 9.5}s</span>
              </div>
            </motion.div>
          )
        })}
      </div>

      {/* Canary Execution Progress or Result Card */}
      <AnimatePresence mode="wait">
        {canaryState === 'running' && (
          <motion.div
            key="canary-running"
            className="canary-progress-box"
            initial={{ opacity: 0, scale: 0.95 }}
            animate={{ opacity: 1, scale: 1 }}
            exit={{ opacity: 0, scale: 0.95 }}
          >
            <div className="canary-spinner-row">
              <span className="sota-spinner" />
              <span>{canaryPhaseText}</span>
            </div>
            <div className="canary-shimmer-bar" />
          </motion.div>
        )}

        {canaryState === 'completed' && canaryResult && (
          <motion.div
            key="canary-done"
            className="canary-result-card"
            initial={{ opacity: 0, y: 10, rotateX: -8 }}
            animate={{ opacity: 1, y: 0, rotateX: 0 }}
            transition={{ type: 'spring', stiffness: 280, damping: 22 }}
          >
            <div className="canary-result-head">
              <span className="canary-status-chip">
                🛡️ {canaryResult.plan?.canary_status || 'UNKNOWN'} (5% test)
              </span>
              <span className="canary-verified-tag">
                {canaryResult.plan?.closed_loop_verified
                  ? 'Verified'
                  : 'Unverified'}
              </span>
            </div>
            <div className="canary-metrics-compare">
              <div>
                <small>PRE-CANARY P95</small>
                <b className="text-danger">
                  {canaryResult.plan?.pre_remediation_health?.p95_latency_ms ??
                    '—'}
                  ms
                </b>
              </div>
              <div className="canary-arrow">➔</div>
              <div>
                <small>POST-CANARY P95</small>
                <b className="text-emerald">
                  {canaryResult.plan?.post_remediation_health?.p95_latency_ms ??
                    '—'}
                  ms
                </b>
              </div>
              <div>
                <small>BANDIT POSTERIOR</small>
                <b className="text-cyan">
                  {Number.isFinite(
                    canaryResult.bandit_posterior?.posterior_mean,
                  )
                    ? (
                        canaryResult.bandit_posterior.posterior_mean * 100
                      ).toFixed(1) + '%'
                    : '—'}
                </b>
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {canaryState === 'error' && <p role="alert">{canaryPhaseText}</p>}
      {restricted && <p>Administrator approval is required to run a canary or change a service.</p>}
      <div className="runbook-action-grid">
        <motion.button
          whileHover={{ scale: 1.02, y: -1 }}
          whileTap={{ scale: 0.98 }}
          className="canary-exec-btn"
          onClick={handleCanaryExecute}
          disabled={restricted || !incidentDetail || canaryState === 'running'}
        >
          🛡️{' '}
          {canaryState === 'completed'
            ? 'Re-Verify 5% Canary Gate'
            : 'Execute 5% Canary + Gate'}
        </motion.button>

        {approved ? (
          <motion.div
            initial={{ opacity: 0, scale: 0.92 }}
            animate={{ opacity: 1, scale: 1 }}
            className="approved-badge"
          >
            {incidentDetail?.simulated
              ? '✓ Sample approved'
              : '✓ Approval recorded'}
          </motion.div>
        ) : (
          <motion.button
            whileHover={{ scale: 1.02 }}
            whileTap={{ scale: 0.98 }}
            className="approve-btn"
            disabled={
              restricted || !incidentDetail ||
              canaryState === 'running' ||
              canaryResult?.plan?.canary_status === 'ABORTED_ROLLED_BACK'
            }
            onClick={async () => {
              if (
                !window.confirm(
                  'Approve the selected runbook in the training environment?',
                )
              )
                return
              try {
                if (incidentDetail?.id && !incidentDetail.simulated) {
                  const result = await api.approveRunbook(incidentId)
                  if (result.status !== 'approved')
                    throw Error('Approval was not confirmed')
                }
                sound.success()
                setApproved(true)
                onApprove?.()
              } catch (err) {
                setCanaryPhaseText('Approval failed · ' + err.message)
                setCanaryState('error')
              }
            }}
          >
            Full Rollout →
          </motion.button>
        )}
      </div>

      <motion.button
        whileHover={{ scale: 1.015, y: -1 }}
        whileTap={{ scale: 0.985 }}
        disabled={member?.role === "viewer"} className="gov-open-dossier-btn"
        onClick={() => {
          sound.click()
          setGovModalOpen(true)
        }}
      >
        📱 Remote Admin Mobile Dossier & Break-Glass Governance →
      </motion.button>

      <AdminGovernanceModal
        isOpen={govModalOpen}
        onClose={() => setGovModalOpen(false)}
        incidentDetail={incidentDetail}
        onApproved={() => {
          setApproved(true)
          if (onApprove) onApprove()
        }}
      />
    </motion.div>
  )
}
