import { instant } from './investigate/model'
import { AccountButton, useMember } from './components/Accounts'
import React, { useEffect, useState, useCallback, lazy, Suspense } from 'react'
import { InvestigationTools } from './components/InvestigationTools'
import { Panel } from './components/Panel'
import { DependencyGraph } from './components/DependencyGraph'
import { IncidentTimeline } from './components/IncidentTimeline'
import { RootCausePanel } from './components/RootCausePanel'
import { EvidencePanel } from './components/EvidencePanel'
import { CounterfactualPanel } from './components/CounterfactualPanel'
import { RunbookPanel } from './components/RunbookPanel'
import { IncidentSidebar } from './components/IncidentSidebar'
import { EvaluationModal } from './components/EvaluationModal'
import { ExecutivePostMortemModal } from './components/ExecutivePostMortemModal'
import { SlackIntegrationModal } from './components/SlackIntegrationModal'
import { UserProfileModal } from './components/UserProfileModal'

import { ChaosStudio } from './components/ChaosStudio'
import { useIncidentSocket } from './hooks/useIncidentSocket'
import { api, RAW_BASE } from './hooks/useApi'
import { DistributedPlatformModal } from './components/DistributedPlatformModal'
import { MobileAdminStandaloneView } from './components/AdminGovernanceModal'
import { sound } from './utils/audio'

const ThreeTopologyView = lazy(() =>
  import('./components/ThreeTopologyView').then((m) => ({
    default: m.ThreeTopologyView,
  })),
)
const ThreeBackground = lazy(() =>
  import('./components/ThreeBackground').then((m) => ({
    default: m.ThreeBackground,
  })),
)
const LiveTelemetryChart = lazy(() =>
  import('./components/LiveTelemetryChart').then((m) => ({
    default: m.LiveTelemetryChart,
  })),
)

export default function App({ still, toggle }) {
  const member = useMember()
  const viewer = member?.role === 'viewer'
  const isMobileAdminMode =
    typeof window !== 'undefined' &&
    new URLSearchParams(window.location.search).get('mode') === 'mobile-admin'

  const [storage, setStorage] = useState('')
  useEffect(() => {
    const controller = new AbortController()
    const check = async () => {
      try {
        const res = await fetch(RAW_BASE.replace(/\/$/, '') + '/ready', { signal: controller.signal })
        const info = await res.json()
        setStorage(!info.ready ? 'Database unavailable' : info.database === 'postgresql'
          ? 'PostgreSQL · pgvector ' + info.pgvector : 'SQLite')
      } catch { if (!controller.signal.aborted) setStorage('') }
    }
    check()
    const timer = setInterval(check, 30000)
    return () => { controller.abort(); clearInterval(timer) }
  }, [])
  const [incidents, setIncidents] = useState([])
  const [selectedIncidentId, setSelectedIncidentId] = useState(null)
  const [incidentDetail, setIncidentDetail] = useState(null)
  const [graphData, setGraphData] = useState({ nodes: [], edges: [] })
  const [services, setServices] = useState([])
  const [impactData, setImpactData] = useState(null)
  const [explanation, setExplanation] = useState(null)
  const [selectedService, setSelectedService] = useState('Payment Service')
  const [toast, setToast] = useState('')
  const [evalModalOpen, setEvalModalOpen] = useState(false)
  const [postMortemOpen, setPostMortemOpen] = useState(false)
  const [slackModalOpen, setSlackModalOpen] = useState(false)
  const [profileModalOpen, setProfileModalOpen] = useState(false)
  const [distributedModalOpen, setDistributedModalOpen] = useState(false)
  const [userName, setUserName] = useState(
    () => localStorage.getItem('aiops_commander_name') || 'Alex Rivera',
  )
  const [currentTime, setCurrentTime] = useState('')
  const [view3D, setView3D] = useState(false)
  const [forecast, setForecast] = useState('')
  const [muted, setMuted] = useState(false)

  const userInitials =
    (userName || 'Alex Rivera')
      .split(' ')
      .map((n) => n[0])
      .join('')
      .toUpperCase()
      .slice(0, 2) || 'AR'

  const notify = (message) => {
    setToast(message)
    setTimeout(() => setToast(''), 3000)
  }

  // Handle live WebSocket events pushed from backend
  const handleWsEvent = useCallback((event) => {
    // Governance events can include sensitive session data. Keep payloads out of logs.
    if (event.type === 'anomaly_detected') {
      sound.alert()
      notify(
        `🚨 Telemetry anomaly detected on ${event.service_name || event.service_id}: ${event.metric_type} (z=${event.z_score?.toFixed(1)})`,
      )
      setServices((prev) =>
        prev.map((s) =>
          s.id === event.service_id || s.name === event.service_name
            ? { ...s, status: event.severity }
            : s,
        ),
      )
    } else if (event.type === 'incident_correlated') {
      sound.alert()
      notify(
        `${event.simulated ? 'Sample · ' : ''}⚡ New incident correlated! Root cause: ${event.root_cause_service}`,
      )
      fetchIncidents(event.incident_id)
    } else if (event.type === 'governance_updated') {
      sound.success()
      const stateLabel = event.session?.status || event.session?.state || 'UPDATED'
      notify(`📱 Remote Admin Phone Action synced: ${stateLabel}`)
    } else if (event.type === 'topology_reset') {
      sound.success()
      notify('🛡️ Cluster returned to nominal state.')
      fetchTopology()
      fetchIncidents()
    }
  }, [])

  const { isConnected } = useIncidentSocket(handleWsEvent)

  // Fetch initial graph & services
  const fetchTopology = async () => {
    try {
      const g = await api.getServiceGraph()
      setGraphData(g)
      const s = await api.getServices()
      setServices(
        s.length > 0
          ? s
          : [
              {
                id: 'api-gateway',
                name: 'API Gateway',
                revenue_weight: 10.0,
                status: 'nominal',
              },
              {
                id: 'auth-service',
                name: 'Auth Service',
                revenue_weight: 7.0,
                status: 'nominal',
              },
              {
                id: 'product-catalog',
                name: 'Product Catalog',
                revenue_weight: 6.0,
                status: 'nominal',
              },
              {
                id: 'order-service',
                name: 'Order Service',
                revenue_weight: 9.0,
                status: 'warning',
              },
              {
                id: 'payment-service',
                name: 'Payment Service',
                revenue_weight: 10.0,
                status: 'critical',
              },
              {
                id: 'inventory-service',
                name: 'Inventory Service',
                revenue_weight: 8.0,
                status: 'nominal',
              },
              {
                id: 'notification-service',
                name: 'Notification Service',
                revenue_weight: 3.0,
                status: 'nominal',
              },
              {
                id: 'shipping-service',
                name: 'Shipping Service',
                revenue_weight: 4.0,
                status: 'nominal',
              },
            ],
      )
    } catch (e) {
      console.warn('Topology fetch error (using fallback defaults):', e)
    }
  }

  // Fetch incidents list
  const fetchIncidents = async (preferred) => {
    try {
      const list = await api.getIncidents()
      if (preferred && /^[a-f0-9-]{36}$/i.test(preferred) && !list.some(i=>i.incident_id===preferred)) {
        const d = await api.getIncidentDetail(preferred).catch(()=>null)
        if (d?.id===preferred && !d.simulated) list.unshift({
          ...d, incident_id:d.id, root_cause_service:d.root_cause_service_name,
          confidence:d.confidence_at_detection, affected_services:d.affected_services.map(s=>s.service_name)
        })
      }
      if (list && list.length > 0) {
        setIncidents(list)
        setSelectedIncidentId(
          (old) =>
            [preferred, old].find(
              (id) => id && list.some((i) => (i.id || i.incident_id) === id),
            ) ||
            list[0].id ||
            list[0].incident_id,
        )
      } else {
        setIncidents([])
        setSelectedIncidentId('inc-default')
      }
    } catch (e) {
      setIncidents([])
      setSelectedIncidentId('inc-default')
    }
  }

  // Trigger correlation manually
  const handleRunCorrelation = async () => {
    if (viewer) return notify('Operator access is required for correlation.')
    sound.whoosh()
    try {
      notify('Running correlation engine...')
      const res = await api.runCorrelation()
      if (res.incidents && res.incidents.length > 0) {
        sound.success()
        notify(
          `${res.simulated ? 'Sample · ' : ''}Correlation complete: ${res.incidents.length} incident(s) isolated`,
        )
        fetchIncidents(res.incidents[0].incident_id)
      } else {
        notify('Correlation complete: Zero unclustered anomalies found')
      }
    } catch (e) {
      notify('Correlation unavailable · ' + e.message)
    }
  }

  // Load incident details when selected
  useEffect(() => {
    if (!selectedIncidentId) return

    let valid = true
    setIncidentDetail(null)
    setImpactData(null)
    setExplanation(null)
    setForecast('')
    const loadDetail = async () => {
      try {
        if (selectedIncidentId === 'inc-2') {
          setSelectedService('Product Catalog')
          setIncidentDetail({
            id: 'inc-2',
            simulated: true,
            root_cause_service_name: 'Product Catalog',
            root_cause_type: 'search_latency',
            confidence_at_detection: 0.82,
            affected_services: ['Product Catalog', 'Search', 'API Gateway'].map(
              (service_name, propagation_order) => ({
                service_name,
                propagation_order,
              }),
            ),
          })
          setImpactData({ impact_score: 48 })
          setExplanation({
            summary: 'Example: a slow catalog query delayed search.',
            evidence: [
              'Catalog response time rose first',
              'Search requests queued at the gateway',
            ],
          })
        } else if (selectedIncidentId !== 'inc-default') {
          const [detail, imp, exp] = await Promise.all([
            api.getIncidentDetail(selectedIncidentId),
            api.getImpact(selectedIncidentId).catch(() => null),
            api.getExplanation(selectedIncidentId).catch(() => null),
          ])
          if (!valid) return
          setIncidentDetail(detail)
          if (detail.root_cause_service_name)
            setSelectedService(detail.root_cause_service_name)
          setImpactData(imp)
          setExplanation(exp)
        } else {
          setSelectedService('Payment Service')
          setIncidentDetail({
            id: 'inc-default',
            simulated: true,
            root_cause_service_name: 'Payment Service',
            root_cause_type: 'db_connection_exhaustion',
            confidence_at_detection: 0.94,
            is_multi_root_cause: false,
            timestamp_start: new Date().toISOString(),
            affected_services: [
              {
                service_id: 'payment',
                service_name: 'Payment Service',
                propagation_order: 0,
                affected_at: new Date().toISOString(),
              },
              {
                service_id: 'order',
                service_name: 'Order Service',
                propagation_order: 1,
                affected_at: new Date().toISOString(),
              },
              {
                service_id: 'api-gateway',
                service_name: 'API Gateway',
                propagation_order: 2,
                affected_at: new Date().toISOString(),
              },
            ],
          })
          setImpactData({ impact_score: 87, severity: 'critical' })
          setExplanation({
            summary:
              'Root cause identified with 94% confidence as database connection pool exhaustion in payment-service, cascading to order-service and api-gateway.',
            evidence: [
              'Connection pool saturation +418% on payment-service',
              'Graph causality: Zero downstream anomalous callees from payment-service',
              'Temporal precedence: Payment anomaly preceded order service latency by 12s',
              'Historical cosine similarity match: 0.94 score',
            ],
          })
        }
      } catch (e) {
        if (valid) notify('Incident details unavailable')
      }
    }

    loadDetail()
    return () => {
      valid = false
    }
  }, [selectedIncidentId])

  useEffect(() => {
    fetchTopology()
    fetchIncidents(location.hash.split('/')[1])

    const updateClock = () => {
      const now = new Date()
      setCurrentTime(now.toISOString().slice(11, 19) + ' UTC')
    }
    updateClock()
    const timer = setInterval(updateClock, 1000)
    return () => clearInterval(timer)
  }, [])

  const activeInc = incidents.find(
    (i) => (i.id || i.incident_id) === selectedIncidentId,
  )

  if (isMobileAdminMode) {
    return <MobileAdminStandaloneView />
  }

  return (
    <div className={still ? 'app-shell quiet' : 'app-shell'}>
      {/* 3D WebGL Background Particle Constellation */}
      <Suspense fallback={null}>
        {!still && <ThreeBackground hasActiveAnomaly={incidents.length > 0} />}
      </Suspense>
      <div className="noise" />

      {/* Top Navigation Bar */}
      <header className="topbar">
        <div className="brand">
          <div className="brand-mark">◇</div>
          <b>AIOps</b>
          <span>/ Root Cause Correlator</span>
        </div>

        <nav>
          <a className="back-link" href="#preview">
            ← AI Preview
          </a>
          <button
            className="active"
            onClick={() => {
              sound.click()
              fetchTopology()
              fetchIncidents()
            }}
          >
            Overview
          </button>
          <button
            onClick={() => {
              sound.click()
              viewer ? notify('Operator access is required for benchmarks.') : setEvalModalOpen(true)
            }}
          >
            30-Scenario Benchmark 📊
          </button>
          <button
            onClick={() => {
              sound.click()
              setPostMortemOpen(true)
            }}
          >
            📄 Executive RCA Report
          </button>
          <button
            onClick={() => {
              sound.click()
              viewer ? notify('Operator access is required to send notifications.') : setSlackModalOpen(true)
            }}
          >
            🔔 Slack Alerts
          </button>
          <button
            onClick={() => {
              sound.click()
              setDistributedModalOpen(true)
            }}
          >
            ⚡ Kafka · gRPC · GraphQL
          </button>
          <button
            onClick={() => {
              sound.click()
              setView3D((v) => !v)
            }}
          >
            {view3D ? '2D Topology View' : '✨ 3D Spatial Mesh'}
          </button>
        </nav>

        <div className="top-actions">
          <button className="sound-toggle-btn" onClick={() => toggle(!still)}>
            {still ? 'Enable motion' : 'Reduce motion'}
          </button>
          <button
            className="sound-toggle-btn"
            onClick={() => {
              const isMuted = sound.toggleMute()
              setMuted(isMuted)
            }}
            title="Toggle Audio Feedback"
          >
            {muted ? '🔇 Sound Off' : '🔊 Sound On'}
          </button>
          <span className="live">
            <i className={isConnected ? 'pulse' : 'disconnected'} />
            {isConnected ? 'LIVE WS' : 'RECONNECTING'}
          </span>
          <span className="time">{currentTime || '08:42:19 UTC'}</span>

          {/* Polished Executive Profile Badge */}
          <button
            className="profile-topbar-btn"
            onClick={() => {
              sound.click()
              setProfileModalOpen(true)
            }}
            title="Commander Profile & Fleet Settings"
          >
            <div className="profile-btn-avatar">{member?.username.slice(0,2).toUpperCase() || userInitials}</div>
            <div className="profile-btn-info">
              <span className="profile-btn-name">{member?.username || userName}</span>
              <span className="profile-btn-role">{member?.role || 'SRE Lead'}</span>
            </div>
            <span className="profile-status-dot" />
          </button>
        </div>
      </header>

      <div className="console-note">
        <AccountButton />
        <a href={incidentDetail?.id && !incidentDetail.simulated ? '#investigate/'+incidentDetail.id : '#investigate'} style={{color:'#c2ef95',fontWeight:700}}>Investigate ↗</a>
        {member && <span>{member.username} · {member.role}</span>}
        <strong>
          {incidentDetail?.simulated || activeInc?.simulated
            ? 'Sample incident'
            : incidentDetail
              ? 'Incident record'
              : 'Loading incident…'}
        </strong>
        <span>{storage && storage + ' · '}Examples use simulated data.</span>
        <InvestigationTools
          incidents={incidents}
          detail={incidentDetail}
          select={setSelectedIncidentId}
          commands={{
            'AI preview': () => {
              location.hash = 'preview'
            },
            'Switch topology view': () => setView3D((v) => !v),
            Benchmarks: () => viewer ? notify('Operator access is required for benchmarks.') : setEvalModalOpen(true),
            'Executive post-mortem': () => setPostMortemOpen(true),
            'Slack and Discord': () => viewer ? notify('Operator access is required to send notifications.') : setSlackModalOpen(true),
            'Kafka, gRPC and GraphQL': () => setDistributedModalOpen(true),
            'Profile and fleet settings': () => setProfileModalOpen(true),
          }}
        />
        <button
          onClick={async () => {
            if (!incidentDetail) return
            if (incidentDetail.simulated) {
              setForecast(
                incidentDetail.id === 'inc-2'
                  ? 'Sample projection · Search +8s, API gateway +15s'
                  : 'Sample projection · Order service +12s, API gateway +24s',
              )
              return
            }
            const id = incidentDetail.id
            try {
              const result = await api.getBlastRadius(id)
              setForecast({
                id,
                text: result.simulated
                  ? 'Sample prediction · Orders +12s, gateway +24s'
                  : result.predictions
                      .map(
                        (p) =>
                          p.service +
                          ' · ' +
                          p.eta_seconds +
                          's (' +
                          Math.round(p.confidence * 100) +
                          '%)',
                      )
                      .join(' / ') || 'No further spread predicted',
              })
            } catch {
              setForecast({ id, text: 'Forecast unavailable' })
            }
          }}
        >
          Predict blast radius
        </button>
        <span role="status">
          {typeof forecast === 'string'
            ? forecast
            : forecast.id === incidentDetail?.id
              ? forecast.text
              : ''}
        </span>
      </div>
      {/* Interactive Chaos Studio Action Toolbar */}
      {(!member || member.drills) && <ChaosStudio
        onInject={(scenario, data) => {
          notify(
            `${data?.simulated ? 'Sample · ' : ''}🔥 Injected Chaos: ${scenario.replace(/_/g, ' ')}`,
          )
          if (data?.incidents) fetchIncidents(data.incidents[0]?.incident_id)
          else handleRunCorrelation()
        }}
        onReset={() => {
          fetchIncidents()
          fetchTopology()
          notify('Reset request completed')
        }}
      />}

      {/* Main Dashboard Grid */}
      <main>
        {/* Left Column: Sidebar with Incidents and Health */}
        <IncidentSidebar
          incidents={incidents}
          selectedIncidentId={selectedIncidentId}
          onSelectIncident={(id) => {
            sound.click()
            setSelectedIncidentId(id)
          }}
          services={services}
          selectedService={selectedService}
          onSelectService={(sname) => {
            setSelectedService(sname)
            notify(`Inspecting telemetry on: ${sname}`)
          }}
          onRunCorrelation={handleRunCorrelation}
          onOpenEvaluation={() => {
            sound.click()
            viewer ? notify('Operator access is required for benchmarks.') : setEvalModalOpen(true)
          }}
        />

        {/* Center Column: Overview Header, Topology View (2D/3D), Live Telemetry, Timeline, and What-If Panel */}
        <div className="content">
          <Panel className="overview">
            <div>
              <span className="eyebrow">ACTIVE INCIDENT CORRELATION</span>
              <h1>
                {incidentDetail?.root_cause_service_name ||
                  activeInc?.root_cause_service ||
                  'Checkout Degradation'}{' '}
                —{' '}
                <span className="overview-sub">
                  {incidentDetail?.root_cause_type?.replace(/_/g, ' ') ||
                    'Investigation'}
                </span>
              </h1>
            </div>
            <div className="stats">
              <div>
                <small>
                  {impactData?.simulated ? 'SAMPLE IMPACT' : 'IMPACT SCORE'}
                </small>
                <b>{impactData?.impact_score ?? '—'}</b>
              </div>
              <div>
                <small>AFFECTED</small>
                <b>
                  {incidentDetail?.affected_services?.length ?? '—'}{' '}
                  <em>services</em>
                </b>
              </div>
              <div>
                <small>{incidentDetail?.simulated ? 'MTTR EXAMPLE' : 'RESOLUTION'}</small>
                <b>{incidentDetail?.simulated ? '14 min' : !incidentDetail ? '—' : incidentDetail.timestamp_end
                  ? Math.ceil((instant(incidentDetail.timestamp_end)-instant(incidentDetail.timestamp_start))/60000)+' min'
                  : 'Open'}</b>
              </div>
            </div>
          </Panel>

          {/* 2D or 3D Topology Visualization */}
          {view3D ? (
            <Panel className="graph-panel">
              <div className="section-head">
                <div className="title-group">
                  <span className="eyebrow">
                    3D SPATIAL TOPOLOGY · SAMPLE FLEET
                  </span>
                  <h2>Spatial Microservice Mesh & Anomaly Wavefronts</h2>
                </div>
                <div className="actions-group">
                  <button
                    className="ghost"
                    onClick={() => {
                      sound.click()
                      setView3D(false)
                    }}
                  >
                    Switch to 2D Flow ↗
                  </button>
                </div>
              </div>
              <Suspense fallback={<p role="status">Loading spatial mesh…</p>}>
                <ThreeTopologyView
                  reduce={still}
                  graphData={graphData}
                  selectedService={selectedService}
                  activeIncident={incidentDetail || activeInc}
                  onSelectService={(sname) => {
                    sound.click()
                    setSelectedService(sname)
                    notify(`Inspecting 3D node: ${sname}`)
                  }}
                />
              </Suspense>
            </Panel>
          ) : (
            <DependencyGraph
              graphData={graphData}
              activeIncident={incidentDetail || activeInc}
              selectedService={selectedService}
              onSelectService={(sname) => {
                sound.click()
                setSelectedService(sname)
              }}
            />
          )}

          {/* Real-time Streaming Telemetry & EWMA Chart */}
          <Suspense fallback={<p role="status">Loading telemetry…</p>}>
            <LiveTelemetryChart selectedService={selectedService} />
          </Suspense>

          {/* Causal Narrative Timeline */}
          <IncidentTimeline
            incidentDetail={incidentDetail}
            onSelectEvent={(evt) => {
              sound.click()
              if (evt.service_name) setSelectedService(evt.service_name)
              notify(evt.time + ' · ' + evt.label)
            }}
          />

          {/* What-If Counterfactual Simulation Panel */}
          <CounterfactualPanel
            key={selectedIncidentId}
            activeIncident={incidentDetail || activeInc}
            onSimulationComplete={(res) => {
              if (res.would_cascade) sound.alert()
              else sound.success()
              notify(
                res.example
                  ? 'Offline threshold simulation complete'
                  : res.would_cascade
                    ? 'Simulation complete: Cascade would still occur'
                    : 'Simulation complete: Cascade fully mitigated!',
              )
            }}
          />
        </div>

        {/* Right Column: AI Root Cause, Evidence Chain, and Runbook Panels */}
        <aside className="right-column">
          <RootCausePanel
            incidentDetail={incidentDetail}
            explanation={explanation}
          />

          <EvidencePanel
            simulated={incidentDetail?.simulated || explanation?.simulated}
            explanation={explanation}
            onEvidenceClick={(item) => {
              sound.click()
              notify(`Evidence: ${item}`)
            }}
          />

          <RunbookPanel
            key={selectedIncidentId}
            incidentDetail={incidentDetail}
            onApprove={() => {
              sound.success()
              notify(
                incidentDetail?.simulated
                  ? 'Sample runbook approved'
                  : 'Runbook approval received',
              )
            }}
          />
        </aside>
      </main>

      {/* Profile & Fleet Settings Modal */}
      <UserProfileModal
        isOpen={profileModalOpen}
        onClose={() => {
          sound.click()
          setProfileModalOpen(false)
        }}
        userName={userName}
        onUpdateUserName={(newName) => {
          setUserName(newName)
          localStorage.setItem('aiops_commander_name', newName)
          notify(`Commander name updated to: ${newName}`)
        }}
        onSelectService={(sname) => {
          setSelectedService(sname)
          notify(`Selected ${sname} for live telemetry inspection`)
        }}
        onInjectChaos={async (serviceId) => {
          try {
            await api.injectChaos(
              serviceId === 'payment-service'
                ? 'db_pool_exhaustion'
                : serviceId === 'auth-service'
                  ? 'memory_leak'
                  : serviceId === 'inventory-service'
                    ? 'cpu_spike'
                    : 'network_latency',
            )
            notify(`🔥 Injected fault on ${serviceId}!`)
            handleRunCorrelation()
          } catch (e) {
            notify(`Fault injection failed: ${e.message}`)
          }
        }}
      />

      {/* Benchmark Evaluation Modal */}
      <EvaluationModal
        isOpen={evalModalOpen}
        onClose={() => {
          sound.click()
          setEvalModalOpen(false)
        }}
      />

      {/* Executive Post-Mortem RCA Modal */}
      <ExecutivePostMortemModal
        isOpen={postMortemOpen}
        onClose={() => {
          sound.click()
          setPostMortemOpen(false)
        }}
        activeIncident={incidentDetail || activeInc}
      />

      {/* Slack & Discord Webhook Integration Modal */}
      <SlackIntegrationModal
        isOpen={slackModalOpen}
        onClose={() => {
          sound.click()
          setSlackModalOpen(false)
        }}
        activeIncident={incidentDetail || activeInc}
      />

      {/* Distributed Platform Modal (Kafka / gRPC / GraphQL) */}
      <DistributedPlatformModal
        isOpen={distributedModalOpen}
        onClose={() => {
          sound.click()
          setDistributedModalOpen(false)
        }}
      />

      {/* Toast Notification */}
      {toast && (
        <div role="status" className="toast">
          {' '}
          {toast}
        </div>
      )}
    </div>
  )
}
