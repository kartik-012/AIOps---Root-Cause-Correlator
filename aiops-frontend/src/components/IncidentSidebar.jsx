// SRE Incident Selector with interactive state micro-animations
import React from 'react'
import { sound } from '../utils/audio'

export function IncidentSidebar({
  incidents,
  services,
  selectedIncidentId,
  onSelectIncident,
  selectedService,
  onSelectService,
  onRunCorrelation,
  onOpenEvaluation,
}) {
  const samples = [
    { name: 'API Gateway', status: 'nominal', subtitle: 'Nominal · 99.99%' },
    { name: 'Order Service', status: 'warn', subtitle: 'Elevated latency' },
    { name: 'Payment Service', status: 'warn', subtitle: 'Upstream impact' },
    {
      name: 'Postgres Primary',
      status: 'warn',
      subtitle: 'Connection saturation',
    },
    { name: 'Notification', status: 'dim', subtitle: 'Healthy' },
  ]

  const serviceList = [...samples]
  for (const s of services || []) {
    const existing = serviceList.find(
      (item) =>
        item.name.toLowerCase().replaceAll(' ', '-') === s.name.toLowerCase(),
    )
    if (existing && s.status)
      Object.assign(existing, {
        status: s.status === 'nominal' ? 'nominal' : 'warn',
        subtitle: s.status,
      })
    if (!existing)
      serviceList.push({ ...s, subtitle: s.status || 'Registered service' })
  }
  return (
    <aside className="panel sidebar-panel">
      {/* Top Scrollable / Stack Section */}
      <div className="sidebar-top-section">
        {/* Active Incidents Section */}
        <div className="cap">INCIDENTS · {incidents.length}</div>

        {incidents.map((inc) => {
          const id = inc.id || inc.incident_id
          return (
            <button
              className={
                'incident-card ' +
                (selectedIncidentId === id ? 'active' : 'inactive')
              }
              key={id}
              onClick={() => onSelectIncident(id)}
            >
              <span className="tag">
                {inc.simulated ? 'SAMPLE' : 'INCIDENT'} ·{' '}
                {String(id).slice(0, 8)}
              </span>
              <h3>{inc.root_cause_service}</h3>
              <p>
                {inc.root_cause_type?.replaceAll('_', ' ')} ·{' '}
                {inc.affected_services?.length} upstream
              </p>
            </button>
          )
        })}
        <div className="cap">TRAINING EXAMPLES</div>
        <div
          className={`incident-card ${selectedIncidentId === 'inc-1' || !selectedIncidentId || selectedIncidentId === 'inc-default' ? 'active' : 'inactive'}`}
          role="button"
          tabIndex={0}
          onKeyDown={(e) => {
            if (e.key === 'Enter' || e.key === ' ') {
              e.preventDefault()
              onSelectIncident('inc-default')
            }
          }}
          onClick={() => {
            sound.click()
            if (onSelectIncident) onSelectIncident('inc-default')
          }}
        >
          <div className="tag">P1 · INVESTIGATING</div>
          <h3>Checkout degradation</h3>
          <p>Payment, Orders and Gateway</p>
        </div>

        <div
          className={`incident-card ${selectedIncidentId === 'inc-2' ? 'active' : 'inactive'}`}
          role="button"
          tabIndex={0}
          onKeyDown={(e) => {
            if (e.key === 'Enter' || e.key === ' ') {
              e.preventDefault()
              onSelectIncident('inc-2')
            }
          }}
          onClick={() => {
            sound.click()
            if (onSelectIncident) onSelectIncident('inc-2')
          }}
        >
          <div className="tag dim-tag">P2 · MONITORING</div>
          <h3>Search latency</h3>
          <p>3 services correlated · 31 min ago</p>
        </div>

        {/* Service Health Section */}
        <div className="cap" style={{ marginTop: '22px' }}>
          SERVICE HEALTH · SAMPLE + REGISTRY
        </div>

        <div className="service-health-list">
          {serviceList.map((s) => {
            const isSelected =
              (selectedService || '').toLowerCase().replaceAll(' ', '-') ===
              s.name.toLowerCase().replaceAll(' ', '-')
            return (
              <div
                key={s.name}
                role="button"
                tabIndex={0}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' || e.key === ' ') {
                    e.preventDefault()
                    onSelectService(s.name)
                  }
                }}
                className={`serv-row ${isSelected ? 'selected' : ''}`}
                onClick={() => {
                  sound.click()
                  if (onSelectService) onSelectService(s.name)
                }}
                title={`Click to inspect ${s.name}`}
              >
                <i className={`dot ${s.status}`} />
                <div>
                  <b>{s.name}</b>
                  <p>{s.subtitle}</p>
                </div>
              </div>
            )
          })}
        </div>
      </div>

      {/* Bottom Fixed Action Section */}
      <div className="sidebar-bottom-section">
        <button
          className="correlate-btn-glass"
          onClick={() => {
            sound.whoosh()
            if (onRunCorrelation) onRunCorrelation()
          }}
        >
          ⚡ Run Live Correlation
        </button>

        <div
          className="bottom-cap cap clickable-cap"
          onClick={() => {
            sound.click()
            if (onOpenEvaluation) onOpenEvaluation()
          }}
          title="Open Synthetic Benchmark Evaluation Suite"
        >
          ◌ Historical matches · Benchmark ↗
        </div>
      </div>
    </aside>
  )
}
