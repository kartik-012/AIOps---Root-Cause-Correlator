import React from 'react'

export function RootCausePanel({ incidentDetail, explanation }) {
  const rootName =
    incidentDetail?.root_cause_service_name ||
    incidentDetail?.root_cause_service ||
    'No service identified'
  const rootType = incidentDetail?.root_cause_type
    ? incidentDetail.root_cause_type.replace(/_/g, ' ')
    : 'Awaiting incident details'
  const confidence =
    incidentDetail?.confidence_at_detection == null
      ? null
      : Math.round(incidentDetail.confidence_at_detection * 100)
  return (
    <div className="panel cause">
      <div className="cause-orb" />

      <h2 className="cause-title">AI reasoning</h2>
      <div className="cause-status">LIKELY ROOT CAUSE</div>
      <h3 className="cause-name">
        {rootType.charAt(0).toUpperCase() + rootType.slice(1)}
      </h3>

      <div className="cause-confidence">
        <span>
          {confidence == null
            ? 'Awaiting evidence'
            : confidence + '% confidence'}
        </span>
        <div className="cause-bar">
          <span style={{ width: `${confidence ?? 0}%` }} />
        </div>
      </div>

      <p className="cause-desc">
        {explanation?.simulated ? 'Example · ' : ''}
        {explanation?.summary || rootName}
      </p>
    </div>
  )
}
