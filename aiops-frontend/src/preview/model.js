// Reference incident. Alert offsets, chart markers and the headline share one clock.
export const chapters = [
  'Preview',
  'Signals',
  'Topology',
  'Trace',
  'AI review',
  'Replay',
  'Decision',
]
export const starts = [0, 4, 8, 12, 16, 21, 26, 30]
export const alerts = [
  { name: 'Payments', at: '08:30:00', base: 42, peak: 1400 },
  { name: 'Orders', at: '08:30:12', base: 71, peak: 1600 },
  { name: 'API gateway', at: '08:30:19', base: 95, peak: 1900 },
]
const seconds = (t) => t.split(':').reduce((n, x) => 60 * n + Number(x), 0)
export const offsets = alerts.map((a) => seconds(a.at) - seconds(alerts[0].at))
export const spread = offsets.at(-1)
export const clock = (s) =>
  new Date((seconds(alerts[0].at) + s) * 1000).toISOString().slice(11, 19)
export const chapterAt = (t) =>
  Math.min(chapters.length - 1, starts.filter((s) => s <= t).length - 1)
export const spans = [
  [
    'GET /checkout',
    0,
    1900,
    0,
    'The gateway includes time spent waiting for all nested calls.',
  ],
  [
    'orders.submit',
    90,
    1600,
    1,
    'Orders spent 1.4 seconds in the payment call.',
  ],
  [
    'payments.charge',
    170,
    1400,
    2,
    'Payments waited for a connection before it could query Postgres.',
  ],
  [
    'pool.acquire',
    205,
    1320,
    3,
    'A connection took 1,320 ms to acquire. Check the pool limit and connection lifetimes.',
  ],
  [
    'postgres.query',
    1532,
    12,
    3,
    'The query took 12 ms. A slow query alone cannot explain the delay in this trace.',
  ],
]
export const ms = (v) => (v >= 1000 ? v / 1000 + ' s' : v + ' ms')
export const scenarios = [
  { name: 'Checkout slowdown', limit: 40, rate: 120, queue: 27 },
  { name: 'Peak traffic', limit: 40, rate: 165, queue: 53 },
  { name: 'Small pool', limit: 25, rate: 120, queue: 64 },
]
// Illustrative fluid queue. Bound spare throughput by the next bottleneck.
// Fractional work is carried across samples. This is not a production forecast.
export function simulate(limit, rate, initial) {
  const capacity = Math.min(120.54, 3 * limit)
  const values = Array.from({ length: 61 }, (_, s) =>
    Math.max(0, Math.ceil(initial + (rate - capacity) * s - 1e-8)),
  )
  return { values, clear: values.indexOf(0), end: values.at(-1) }
}
export function safety(limit, budget, other) {
  const need = limit * 5 + other
  const known =
    Number.isInteger(budget) &&
    budget > 0 &&
    Number.isInteger(other) &&
    other >= 0
  return { need, known, ready: known && need <= budget * 0.8 }
}
export const evidence = [
  ['Pool capacity', 'All 40 connections were busy. 27 requests waited.', 1],
  [
    'Trace timing',
    'The query took 12 ms. Acquiring a connection took 1,320 ms.',
    3,
  ],
  ['Alert order', 'Payments crossed its limit before both callers.', 2],
]
export const answers = [
  [
    'Why 19 seconds?',
    /19|first|start|order|gateway|time|seconds|slow|spread/,
    'Payments alerted at 08:30:00 UTC. Orders followed at +12 s and the gateway at +' +
      spread +
      ' s. This is the simulated alert gap, not the time the engine took to detect the fault.',
    1,
  ],
  [
    'What changed?',
    /deploy|change|config|why|cause|pool|payment/,
    'Deployment #4821 cut the per-replica pool from 100 to 40 six seconds before the alert. A saturated pool supports this hypothesis, but a leak is still possible.',
    4,
  ],
  [
    'Could it be Postgres?',
    /postgres|database|sql|trace|query|span/,
    'Only 12 ms went to the sampled query. The 1,320 ms connection wait accounts for 94.3% of the Payments span. Inspect other traces before ruling out database contention.',
    3,
  ],
  [
    'What if traffic increases?',
    /rate|traffic|replay|what if|load/,
    'At 165 requests/s, the model’s downstream bottleneck prevents recovery even with 100 connections. Try Peak traffic in Replay.',
    5,
  ],
  [
    'Is rollback safe?',
    /safe|roll|canary|fix|budget|capacity|approve/,
    'Check database headroom across all five replicas plus other workloads. A successful replay alone cannot authorize production changes.',
    6,
  ],
  [
    'What would disprove this?',
    /leak|disprove|evidence|alternative/,
    'If the queue persists with the original limit and the same workload, examine connection lifetimes and unreleased handles. The current trace cannot exclude a leak.',
    4,
  ],
]
export function answer(q) {
  const exact = answers.find(([question]) => question === q)
  const ranked = [4, 5, 2, 3, 0, 1].map((i) => answers[i])
  return (
    exact ||
    ranked.find(([, pattern]) => pattern.test(q.toLowerCase())) || [
      '',
      null,
      'There is no evidence for that in this replay. Ask about the alert times, query duration, deployment, leak, traffic or rollback.',
      4,
    ]
  )
}
