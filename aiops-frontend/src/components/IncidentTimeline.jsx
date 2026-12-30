import React from 'react'

// SQLite returns naive UTC, Postgres includes an offset.
function utc(value) {
  if (!value) return '—'
  const time = new Date(
    /(?:Z|[+-]\d{2}:?\d{2})$/i.test(value) ? value : value + 'Z',
  )
  return Number.isFinite(time.valueOf())
    ? time.toISOString().slice(11, 19)
    : '—'
}

export function IncidentTimeline({ incidentDetail, onSelectEvent }) {
  const [expanded, expand] = React.useState(false)
  const hops = incidentDetail?.affected_services || []
  const observed = hops
    .filter((s) => s.affected_at)
    .map((s) => ({
      ...s,
      time: utc(s.affected_at),
      label: s.service_name || s.service_id,
    }))
  const events =
    !incidentDetail?.simulated && observed.length
      ? [
          {
            time: utc(incidentDetail.timestamp_start),
            label: incidentDetail.root_cause_service_name,
            service_name: incidentDetail.root_cause_service_name,
            isFinal: true,
          },
          ...observed.filter(
            (s) => s.service_name !== incidentDetail.root_cause_service_name,
          ),
        ]
      : [
          { time: '08:27:04', label: 'Deployment', isFinal: false },
          { time: '08:30:17', label: 'Pool growth', isFinal: false },
          { time: '08:34:42', label: 'Latency spike', isFinal: false },
          { time: '08:37:15', label: 'Error cascade', isFinal: false },
          { time: '08:41:33', label: 'Root cause', isFinal: true },
        ]

  return (
    <div className="panel timeline-panel">
      <div className="timeline-header">
        <div>
          <span className="eyebrow">
            {!incidentDetail?.simulated && observed.length
              ? 'INCIDENT · UTC'
              : 'EXAMPLE TIMELINE'}
          </span>
          <h2>Incident reconstruction</h2>
        </div>
        <button className="ghost" onClick={() => expand(!expanded)}>
          {expanded ? 'Collapse' : 'Expand timeline ↗'}
        </button>
      </div>

      <div
        className="events-track"
        style={expanded ? { flexDirection: 'column', gap: 18 } : undefined}
      >
        {events.map((evt, idx) => (
          <div
            key={idx}
            className={`event-step ${evt.isFinal ? 'final' : ''}`}
            onClick={() => onSelectEvent && onSelectEvent(evt)}
          >
            <i />
            <b>{evt.time}</b>
            <span>{evt.label}</span>
          </div>
        ))}
      </div>
    </div>
  )
}
