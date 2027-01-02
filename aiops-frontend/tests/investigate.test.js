import test from 'node:test'
import assert from 'node:assert/strict'
import {
  signals,
  clock,
  handoff,
  example,
  lookupRecord,
} from '../src/investigate/model.js'

test('uses recorded gaps across offsets and UTC midnight without mutating input', () => {
  const record = {
    affected_services: [],
    anomalies: [
      { service_id: 'B', detected_at: '2026-05-13T01:00:06.500+01:00' },
      { service_id: 'C', detected_at: 'invalid' },
      { service_id: 'A', detected_at: '2026-05-12T23:59:59' },
    ],
  }
  assert.deepEqual(
    signals(record).map((s) => [s.name, s.offset]),
    [
      ['A', 0],
      ['B', 7.5],
    ],
  )
  assert.equal(clock(record.anomalies[0].detected_at), '00:00:06')
  assert.equal(clock('invalid'), '—')
})

test('handoff identifies simulation and traces the full sequence', () => {
  const report = handoff(example)
  for (const term of [
    'Simulation',
    '+19s',
    'payment-service',
    'Competing hypothesis',
    'Call paths',
  ])
    assert.ok(report.includes(term))
  assert.equal(example.team, null)
})

test('handoff preserves team ownership, event and prior feedback', () => {
  const data = {
    ...example,
    previous: [{ id: 'prev', flagged: true, similarity: 0.823 }],
    team: {
      owner: 'alex',
      phase: 'monitoring',
      events: [
        {
          actor: 'kim',
          kind: 'assign',
          note: 'Check p95',
          occurred_at: '2026-01-01',
        },
      ],
    },
  }
  const text = handoff(data)
  assert.match(text, /Owner · alex/)
  assert.match(text, /prev · 82% similar · flagged/)
  assert.match(text, /kim · assign · Check p95/)
})

test('model-off lookup answers the selected question from the same evidence', () => {
  const ask = (q) => lookupRecord(example.incident, example, q)
  assert.match(
    ask('Which service triggered first?'),
    /payment-service 08:30:00/,
  )
  assert.match(ask('Was there a deployment?'), /100 to 40/)
  assert.match(ask('What else could explain it?'), /Long-running queries/)
  assert.match(ask('Any similar incidents?'), /No prior matches/)
  assert.match(ask('What is the weather?'), /No matching evidence/)
})

test('root service stays named when the affected list only contains callers', () => {
  const incident = {
    ...example.incident,
    affected_services: [],
    anomalies: [{ service_id: 'pay', detected_at: '2026-05-13T01:00:06Z', z_score: 3 }],
  }
  assert.equal(signals(incident)[0].name, 'payment-service')
  assert.ok(handoff({ ...example, incident }).includes('+0s · payment-service'))
})

test('handoff masks common secrets and contact details without changing history', () => {
  const note = 'token=mytest https://internal.example/address contact@example.org Bearer test123 10.0.0.1 +441234567890'
  const record = {...example,team:{events:[{actor:'test',kind:'note',note}]}}
  const result = handoff(record)
  assert.doesNotMatch(result,/mytest|internal.example|contact@|test123|10\.0\.0\.1|441234567890/)
  assert.match(result,/REDACTED/)
  assert.equal(record.team.events[0].note,note)
})
