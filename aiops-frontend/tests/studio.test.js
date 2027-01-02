import test from 'node:test'
import assert from 'node:assert/strict'
import {
  demo,
  ranked,
  verdict,
  cluster,
  importRows,
  similar,
  advance,
  impact,
  cohorts,
  percentile,
} from '../src/studio/model.js'

test('ranking respects evidence boundaries and ties', () => {
  assert.equal(verdict(ranked(demo.slice(0, 4))), 'Unresolved')
  assert.equal(
    verdict(
      ranked([
        { name: 'A', z: 4, t: 1 },
        { name: 'B', z: 4, t: 1 },
      ]),
    ),
    'Unresolved',
  )
  assert.equal(verdict(ranked(demo)), 'Payments')
  assert.equal(verdict(ranked(demo, true)), 'Ledger')
  assert.equal(verdict(ranked(demo)), 'Payments')
})
test('reversible groups preserve each sample', () => {
  const groups = cluster(demo)
  assert.equal(groups.length, 8)
  assert.deepEqual(groups.flat(), demo)
  assert.equal(similar(demo)[0].id, 'INC-148')
  assert.deepEqual(similar([]), [])
})
test('deduplicate normalized imports and discard unapproved fields', () => {
  const entry = { ...demo[0], private: 'redacted' }
  const result = importRows([entry, entry])
  assert.equal(result.length, 1)
  assert.equal(result[0].private, undefined)
  assert.throws(() => importRows([entry, { ...entry, t: 9 }]), /row 2/)
  assert.throws(() => importRows([{ ...entry, t: -5 }]), /row 1/)
  assert.throws(() => importRows([null]), /row 1/)
})
test('budget and canary use unsampled denominators', () => {
  const m = impact(cohorts)
  assert.equal(m.count, 10000)
  assert.equal(m.lost, 196)
  assert.equal(m.excess, 176)
  assert.equal(m.used.toFixed(2), '3.92')
  assert.equal(m.stop, true)
  assert.equal(impact([cohorts[0], cohorts[0]]).stop, false)
  assert.equal(percentile([{ t: 12 }, { t: 5 }], 't', 0.95), 12)
})
test('unapproved actions and failed recovery cannot be verified', () => {
  assert.equal(advance('pending', 'Approve', 'Operator', true), 'pending')
  assert.equal(advance('pending', 'Approve', 'Reviewer', true), 'approved')
  assert.equal(advance('observed', 'Verify', 'Operator', false), 'observed')
  assert.equal(advance('observed', 'Rollback', 'Operator', false), 'reverted')
  assert.equal(
    advance('rejected', 'Run simulation', 'Operator', true),
    'rejected',
  )
})
test('OTLP uses nanoseconds, drops free text and rejects invalid intervals', () => {
  const span = {
    spanId: '0123456789abcdef',
    startTimeUnixNano: '1790000000000000000',
    endTimeUnixNano: '1790000000088000000',
    name: 'sensitive',
    status: { code: 2 },
  }
  const doc = {
    resourceSpans: [
      {
        resource: {
          attributes: [{ key: 'service.name', value: { stringValue: 'edge' } }],
        },
        scopeSpans: [{ spans: [span, span] }],
      },
    ],
  }
  assert.deepEqual(importRows(doc), [
    { id: span.spanId, t: 0, name: 'edge', label: 'failed span', z: 0, ms: 88 },
  ])
  span.endTimeUnixNano = span.startTimeUnixNano
  assert.throws(() => importRows(doc), /Invalid OTLP span 1/)
})
import { dispatch, initial, quota, rotation } from '../src/studio/dispatch.js'
test('acknowledgement stops escalation, fallback fires at most once', () => {
  assert.equal(rotation(23)[1].name, 'Ari')
  const page = dispatch(initial(), { type: 'page', hour: 9 })
  const pass = (s) =>
    Array.from({ length: 12 }).reduce(
      (state) => dispatch(state, { type: 'minute' }),
      s,
    )
  assert.equal(pass(dispatch(page, { type: 'ack' })).page.escalated, false)
  const late = pass(page)
  assert.equal(
    late.log.filter((l) => l.message.includes('Escalated')).length,
    1,
  )
  assert.equal(late.log[0].at, 5)
  assert.equal(dispatch(late, { type: 'ack' }).page.ackAt, 12)
})
test('handoff is pending until accepted and duplicate notifications reuse a receipt', () => {
  const pending = dispatch(initial(), {
    type: 'handoff',
    role: 'Commander',
    target: 'Kai',
  })
  assert.equal(pending.roles.Commander, 'Ari')
  const active = dispatch(pending, { type: 'accept' })
  assert.equal(active.roles.Commander, 'Kai')
  const failed = dispatch(active, { type: 'deliver', fail: true })
  const sent = dispatch(failed, { type: 'deliver', fail: false })
  assert.equal(sent.ticket.attempts, 2)
  assert.ok(sent.ticket.receipt)
  assert.equal(dispatch(sent, { type: 'deliver' }), sent)
})
test('a task needs a later verified run and rollback removes open-task eligibility', () => {
  const done = dispatch(initial(), { type: 'run', pass: true })
  const current = dispatch(done, {
    type: 'task',
    owner: 'Kai',
    due: '2027-03-15',
    title: 'Replay',
  })
  const close = { type: 'close', id: 1 }
  assert.equal(dispatch(current, close), current)
  const verified = dispatch(current, { type: 'run', pass: true })
  assert.equal(dispatch(verified, close).tasks[0].proof, 2)
  const rollback = dispatch(verified, { type: 'run', pass: false })
  assert.equal(dispatch(rollback, close), rollback)
})
test('quota warnings precede exhaustion and missing data stays unknown', () => {
  assert.deepEqual(
    [0, 80, 100, null].map((n) => quota(n, 100)),
    ['Available', 'Warning', 'Exhausted', 'Unknown'],
  )
})
import { playback, compareGraph, graph } from '../src/studio/model.js'
test('late telemetry changes arrival order without changing observed time', () => {
  const replay = playback(demo, true)
  assert.equal(replay.find((r) => r.z).id, 'A15')
  assert.equal(replay.find((r) => r.id === 'A14').observed, 7)
  assert.equal(demo.find((r) => r.z).id, 'A14')
})
test('changing the current graph leaves the incident snapshot intact', () => {
  const original = structuredClone(graph)
  const changed = graph.slice(1).concat([['Edge', 'Risk']])
  assert.deepEqual(compareGraph(graph, changed), {
    added: [['Edge', 'Risk']],
    removed: [['Edge', 'Checkout']],
  })
  assert.deepEqual(graph, original)
})

import { release, drafts } from '../src/studio/runbooks.js'
test('training procedure covers each state and keeps internal details out of updates', () => {
  for (const state of [
    'ready',
    'pending',
    'approved',
    'observed',
    'verified',
    'reverted',
    'rejected',
  ]) {
    assert.ok(release.steps[state])
    for (const phase of ['open', 'monitoring', 'resolved']) {
      const result = drafts('payments.local / oncall-name', phase, state, 900)
      assert.match(result.internal, /payments.local/)
      assert.doesNotMatch(
        result.external,
        /payments.local|oncall-name|900|simulation/,
      )
    }
  }
})
