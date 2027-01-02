export const graph = [
  ['Edge', 'Checkout'],
  ['Checkout', 'Payments'],
  ['Checkout', 'Inventory'],
  ['Payments', 'Ledger'],
  ['Payments', 'Risk'],
  ['Inventory', 'Cache'],
]
export const demo = [
  ['D12', 'Payments', 0, 'v4.8 rollout', 0],
  ['T81', 'Payments', 4, 'POST /charge', 0, 892],
  ['T82', 'Risk', 5, 'score', 0, 53],
  ['T83', 'Ledger', 6, 'commit', 0, 128],
  ['A14', 'Payments', 7, 'pool wait', 5.7],
  ['A15', 'Ledger', 11, 'write latency', 3.3],
  ['A16', 'Checkout', 14, 'timeouts', 4.1],
  ['A17', 'Checkout', 15, 'timeouts', 4.1],
  ['A18', 'Edge', 19, '5xx rate', 3.6],
].map(([id, name, t, label, z, ms]) => ({ id, name, t, label, z, ms }))
export const cohorts = [
  {
    version: '4.7',
    regions: [
      ['US', 5000, 8],
      ['EU', 3000, 8],
    ],
    latency: 204,
  },
  {
    version: '4.8',
    regions: [
      ['US', 1150, 106],
      ['EU', 850, 74],
    ],
    latency: 936,
  },
]
export const percent = (n) =>
  Number.isFinite(n) ? (n * 100).toFixed(2) + '%' : '—'
export function impact(sets, objective = 0.995) {
  const rows = sets.map((c) => {
    const count = c.regions.reduce((a, r) => a + r[1], 0),
      lost = c.regions.reduce((a, r) => a + r[2], 0)
    return { ...c, count, lost, rate: lost / count }
  })
  const count = rows.reduce((a, r) => a + r.count, 0),
    lost = rows.reduce((a, r) => a + r.lost, 0)
  return {
    rows,
    count,
    lost,
    used: lost / (count * (1 - objective)),
    success: 1 - lost / count,
    excess: rows[1].lost - rows[1].count * rows[0].rate,
    stop:
      rows[1].rate > rows[0].rate + 0.01 ||
      rows[1].latency > rows[0].latency * 1.5,
  }
}
export function ranked(rows, challenged = false) {
  const alerts = rows.filter((r) => r.z)
  const slow = rows.filter((r) => r.ms).sort((a, b) => b.ms - a.ms)[0]
  return [...new Set(alerts.map((r) => r.name))]
    .map((name) => {
      const signals = alerts.filter((r) => r.name === name)
      const first = signals[0],
        early = first.t === alerts[0].t
      const release = rows.find(
        (r) => r.name === name && r.label === 'v4.8 rollout' && r.t <= first.t,
      )
      const checks = [
        [
          early ? 3 : 0,
          first,
          early ? 'Earliest alert' : 'Alert followed another service',
        ],
        [
          Math.min(3, Math.floor(Math.abs(first.z) / 2)),
          first,
          'Deviation ' + first.z + 'σ',
        ],
        ...(slow
          ? [
              [
                slow.name === name ? 2 : 0,
                slow,
                slow.name === name
                  ? 'Longest recorded span'
                  : 'Slowest span elsewhere',
              ],
            ]
          : []),
        ...(release ? [[2, release, 'Recent rollout']] : []),
      ]
      if (challenged && ['Payments', 'Ledger'].includes(name))
        checks.push([
          name === 'Ledger' ? 7 : -3,
          null,
          'What-if · independent clients also see slow ledger writes',
        ])
      return { name, checks, score: checks.reduce((s, x) => s + x[0], 0) }
    })
    .sort((a, b) => b.score - a.score)
    .slice(0, 3)
}
export const verdict = (list) =>
  !list.length || list[0].score === list[1]?.score ? 'Unresolved' : list[0].name
export function cluster(rows) {
  const groups = []
  for (const r of rows) {
    const g =
      r.z &&
      groups.find(
        (g) =>
          g[0].name === r.name &&
          g[0].label === r.label &&
          g[0].z === r.z &&
          r.t - g[0].t <= 3,
      )
    if (g) g.push(r)
    else groups.push([r])
  }
  return groups
}
export function similar(rows) {
  const keys = new Set(rows.map((r) => r.label))
  return [
    [
      'INC-148',
      'Connection starvation',
      ['pool wait', 'timeouts', '5xx rate'],
      'Stopped the rollout. Pool waits cleared.',
    ],
    [
      'INC-095',
      'Slow storage',
      ['write latency', 'timeouts'],
      'Moved writes to the healthy partition after fencing.',
    ],
    [
      'INC-087',
      'Network saturation',
      ['packet loss', '5xx rate'],
      'Reduced retry traffic.',
    ],
  ]
    .map(([id, cause, labels, action]) => {
      const common = labels.filter((l) => keys.has(l))
      return {
        id,
        cause,
        action,
        common,
        similarity: common.length / Math.sqrt(labels.length * keys.size),
      }
    })
    .filter((r) => r.similarity > 0)
    .sort((a, b) => b.similarity - a.similarity)
}
// Normalize OTLP/JSON server spans. Never keep resource attributes other than service.name.
export function otlpRows(doc) {
  const result = []
  for (const resource of doc.resourceSpans) {
    const name = resource.resource?.attributes?.find(
      (a) => a.key === 'service.name',
    )?.value?.stringValue
    if (!Array.isArray(resource.scopeSpans)) throw Error('Missing scopeSpans.')
    for (const scope of resource.scopeSpans) {
      if (!Array.isArray(scope.spans)) throw Error('Missing spans.')
      for (const span of scope.spans) {
        const { spanId, startTimeUnixNano: start, endTimeUnixNano: end } = span
        if (
          !/^[0-9a-f]{16}$/i.test(spanId) ||
          !/^\d{1,20}$/.test(start) ||
          !/^\d{1,20}$/.test(end) ||
          typeof start !== 'string' ||
          typeof end !== 'string' ||
          BigInt(end) <= BigInt(start)
        )
          throw Error('Invalid OTLP span ' + (result.length + 1))
        result.push({
          id: spanId,
          name,
          label: span.status?.code === 2 ? 'failed span' : 'request span',
          start: BigInt(start),
          ms: Number(BigInt(end) - BigInt(start)) / 1e6,
        })
      }
    }
  }
  const first = result.reduce(
    (t, row) => (t === null || row.start < t ? row.start : t),
    null,
  )
  return result.map((row) => ({
    ...row,
    t: Number((row.start - first) / 1000000000n),
  }))
}
export function importRows(json) {
  if (Array.isArray(json?.resourceSpans)) json = otlpRows(json)
  if (!Array.isArray(json) || !json.length || json.length > 300)
    throw Error('Expected 1–300 normalized events.')
  const seen = new Map()
  for (const [i, row] of json.entries()) {
    const { id, name, t, label, z = 0, ms } = row || {}
    if (
      ![id, name, label].every(
        (v) => typeof v === 'string' && /^[a-zA-Z0-9._ /-]{1,40}$/.test(v),
      ) ||
      !Number.isInteger(t) ||
      t < 0 ||
      t > 86400 ||
      !Number.isFinite(z) ||
      Math.abs(z) > 100 ||
      (ms !== undefined && (!Number.isFinite(ms) || ms <= 0 || ms > 86400000))
    )
      throw Error(
        'Invalid ID, service, label, time or measurement on row ' + (i + 1),
      )
    const entry = { id, name, t, label, z, ms }
    if (seen.has(id) && JSON.stringify(seen.get(id)) !== JSON.stringify(entry))
      throw Error('Conflicting ID on row ' + (i + 1))
    seen.set(id, entry)
  }
  return [...seen.values()].sort((a, b) => a.t - b.t)
}
export const transitions = {
  ready: { Propose: 'pending' },
  pending: { Approve: 'approved', Reject: 'rejected' },
  approved: { 'Run simulation': 'observed', Rollback: 'reverted' },
  observed: { Verify: 'verified', Rollback: 'reverted' },
  verified: { Rollback: 'reverted' },
  rejected: { Propose: 'pending' },
  reverted: { Propose: 'pending' },
}
export function advance(stage, action, role, healthy) {
  if (
    (['Approve', 'Reject'].includes(action) ? 'Reviewer' : 'Operator') !== role
  )
    return stage
  if (action === 'Verify' && !healthy) return stage
  return transitions[stage]?.[action] || stage
}
export function percentile(rows, key, p) {
  const values = rows
    .map((r) => r[key])
    .filter(Number.isFinite)
    .sort((a, b) => a - b)
  return values[Math.ceil(p * values.length) - 1] ?? '—'
}
export function playback(rows, delayed) {
  if (!delayed) return rows
  return rows
    .map((r) => (r.id === 'A14' ? { ...r, observed: r.t, t: 17 } : r))
    .sort((a, b) => a.t - b.t)
}
export function compareGraph(before, now) {
  const key = (e) => JSON.stringify(e)
  const delta = (a, b) => {
    const known = new Set(b.map(key))
    return a.filter((e) => !known.has(key(e)))
  }
  return { added: delta(now, before), removed: delta(before, now) }
}
