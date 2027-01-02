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
