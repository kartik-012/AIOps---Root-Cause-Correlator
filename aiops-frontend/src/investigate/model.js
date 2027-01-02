export function instant(value) {
  if (!value) return NaN
  return Date.parse(/(?:Z|[+-]\d\d:\d\d)$/i.test(value) ? value : value + 'Z')
}
export const clock = (value) =>
  Number.isFinite(instant(value))
    ? new Date(instant(value)).toISOString().slice(11, 19)
    : '—'
export const title = (value) => (value || 'Unknown').replaceAll('_', ' ')
export const confidence = (value) =>
  value == null ? '—' : Math.round(value * 100) + '%'
export const elapsed = (n) => '+' + Number(n.toFixed(2)) + 's'

export function signals(detail) {
  const names = new Map(
    detail.affected_services.map((s) => [s.service_id, s.service_name]),
  )
  if (detail.root_cause_service_id && detail.root_cause_service_name)
    names.set(detail.root_cause_service_id, detail.root_cause_service_name)
  const rows = detail.anomalies
    .map((a) => ({
      ...a,
      name: names.get(a.service_id) || a.service_id,
      time: instant(a.detected_at),
    }))
    .filter((a) => Number.isFinite(a.time))
    .sort((a, b) => a.time - b.time)
  return rows.map((a) => ({ ...a, offset: (a.time - rows[0].time) / 1000 }))
}

export function handoff(data) {
  const { incident: d, team, assessment: a, previous } = data
  const lines = [
    '# Incident ' + d.id,
    data.environment +
      ' · ' +
      (team?.phase || (d.timestamp_end ? 'resolved' : 'open')),
    'Owner · ' + (team?.owner || 'Unassigned'),
    'Start · ' + d.timestamp_start + ' UTC',
    'Suspected origin · ' + (d.root_cause_service_name || 'Unknown'),
    'Hypothesis · ' +
      title(d.root_cause_type) +
      ' (' +
      confidence(d.confidence_at_detection) +
      ')',
    '',
    '## Alert sequence',
    ...signals(d).map(
      (s) =>
        '- ' +
        elapsed(s.offset) +
        ' · ' +
        s.name +
        ' · ' +
        title(s.metric_type) +
        ' · z = ' +
        s.z_score.toFixed(2),
    ),
    '',
    '## Evidence',
    ...a.checks.map((c) => '- ' + c.label + ' (' + c.state + ') · ' + c.text),
    '',
    '## Competing hypothesis',
    a.alternative,
    a.test,
    '',
    '## Similar incidents',
    ...previous.map(
      (p) =>
        '- ' +
        p.id +
        ' · ' +
        confidence(p.similarity) +
        ' similar · ' +
        (p.flagged ? 'flagged' : 'unflagged'),
    ),
    '',
    '## Latest team activity',
    ...(team?.events || []).map(
      (e) =>
        '- ' +
        e.occurred_at +
        ' · ' +
        e.actor +
        ' · ' +
        e.kind +
        ' · ' +
        e.note,
    ),
  ]
  return lines.map(redactExport).join('\n')
}

// Apply only at the export boundary. The responder's original note stays intact.
export function redactExport(line) {
  return String(line)
    .replace(/\b(?:https?|postgresql|redis):\/\/[^\s]+/gi,'REDACTED')
    .replace(/\b(?:authorization\s*:\s*)?bearer\s+\S+/gi,'REDACTED')
    .replace(/\b(?:api[-_ ]?key|token|password|secret|access_token|sessionid)\s*[:=]\s*(?:"[^"]*"|'[^']*'|\S+)/gi,'REDACTED')
    .replace(/[\w.+-]+@[\w.-]+\.[a-z]{2,}/gi,'REDACTED')
    .replace(/\b(?:\d{1,3}\.){3}\d{1,3}\b/g,'REDACTED')
    .replace(/(?<!\w)(?:\+?\d[ -]?){10,15}(?!\w)/g,'REDACTED')
    .replace(/[\r\n\t]/g,' ')
}

// This walkthrough never writes fabricated records to the workspace.
export const example = {
  environment: 'Simulation',
  previous: [],
  team: null,
  incident: {
    id: 'example',
    simulated: true,
    root_cause_service_id: 'pay',
    root_cause_service_name: 'payment-service',
    confidence_at_detection: null,
    root_cause_type: 'db_connection_exhaustion',
    timestamp_start: '2026-01-01T08:30:00',
    affected_services: [
      ['pay', 'payment-service'],
      ['order', 'order-service'],
      ['edge', 'api-gateway'],
    ].map(([service_id, service_name]) => ({ service_id, service_name })),
    anomalies: [
      ['pay', 'connection_pool', 5.4, 0],
      ['order', 'latency_ms', 3.8, 12],
      ['edge', 'error_rate', 3.1, 19],
    ].map(([service_id, metric_type, z_score, t], i) => ({
      id: String(i),
      service_id,
      metric_type,
      z_score,
      severity: i ? 'high' : 'critical',
      detected_at: '2026-01-01T08:30:' + String(t).padStart(2, '0'),
    })),
  },
  assessment: {
    edges: [
      { from: 'edge', to: 'order' },
      { from: 'order', to: 'pay' },
    ],
    checks: [
      {
        state: 'support',
        label: 'First signal',
        text: 'Payments alerted before Orders and the gateway.',
      },
      {
        state: 'support',
        label: 'Call paths',
        text: 'Both callers reach Payments in the example topology.',
      },
      {
        state: 'context',
        label: 'Change window',
        text: 'The example pool limit fell from 100 to 40 six seconds before the first alert.',
      },
    ],
    alternative: 'Long-running queries could also tie up connections.',
    test: 'Compare connection wait time with query duration across more traces.',
  },
}

// Local lookup stays available on the signed-in page when inference is off.
export function lookupRecord(detail, investigation, question) {
  const a = investigation?.assessment
  const rows = signals(detail)
  if (/deploy|change window|release/i.test(question)) {
    return (
      a?.checks.find((c) => c.label === 'Change window')?.text ||
      'Open Evidence in Investigate to check deployment history.'
    )
  }
  if (/what else|alternative|rule out|next|check/i.test(question)) {
    return a
      ? [a.alternative, a.test].join(' ')
      : 'Open Investigate to review the competing hypothesis and next check.'
  }
  if (/evidence|support|contradict/i.test(question)) {
    return a
      ? a.checks.map((c) => c.text).join(' ')
      : 'Open Investigate to review signal order and dependency checks.'
  }
  if (/similar|previous|history/i.test(question)) {
    return !investigation
      ? 'Open Investigate to compare previous incidents.'
      : investigation.previous
          .map(
            (p) =>
              p.id.slice(0, 8) +
              ' · ' +
              title(p.cause) +
              ' · ' +
              confidence(p.similarity) +
              ' similar' +
              (p.flagged ? ' · flagged false positive' : ''),
          )
          .join('\n') || 'No prior matches retrieved.'
  }
  if (/first|when|anomal|alert|metric|gap|time/i.test(question)) {
    if (!rows.length) return 'No linked anomaly timestamps.'
    return (
      'Alert gap ' +
      elapsed(rows.at(-1).offset) +
      '. ' +
      rows
        .slice(0, 8)
        .map(
          (r) =>
            r.name +
            ' ' +
            clock(r.detected_at) +
            ' UTC · ' +
            title(r.metric_type) +
            ' z=' +
            r.z_score.toFixed(2),
        )
        .join(' → ')
    )
  }
  if (/cause|origin|summary|diagnos|happened/i.test(question)) {
    return (
      'Suspected origin · ' +
      (detail.root_cause_service_name || 'Unknown') +
      ' — ' +
      title(detail.root_cause_type) +
      ' · ' +
      confidence(detail.confidence_at_detection)
    )
  }
  return 'No matching evidence found. Try one of the suggested questions.'
}
