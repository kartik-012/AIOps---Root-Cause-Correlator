import { test } from 'node:test'
import assert from 'node:assert/strict'
import {
  alerts,
  offsets,
  spread,
  clock,
  starts,
  chapters,
  chapterAt,
  simulate,
  scenarios,
  spans,
  safety,
  answer,
  answers,
} from '../src/preview/model.js'

test('alert offsets and labels share one UTC clock', () => {
  assert.deepEqual(offsets, [0, 12, 19])
  assert.equal(spread, 19)
  assert.deepEqual(
    offsets.map(clock),
    alerts.map((a) => a.at),
  )
  assert.equal(clock(-6), '08:29:54')
})
test('playback reaches all chapters and stays on the decision at the end', () => {
  assert.equal(starts.length, chapters.length + 1)
  starts.slice(0, -1).forEach((t, i) => {
    assert.equal(chapterAt(t), i)
    assert.equal(chapterAt(starts[i + 1] - 0.1), i)
  })
  assert.equal(chapterAt(30), 6)
})
test('child spans fit inside the sampled request', () => {
  const stack = []
  for (const [, start, duration, depth] of spans) {
    if (depth) {
      const [a, b] = stack[depth - 1]
      assert.ok(start >= a && start + duration <= b)
    }
    stack[depth] = [start, start + duration]
  }
})
test('baseline holds 27 queued and the restored pool clears after 50 seconds', () => {
  assert.equal(simulate(40, 120, 27).clear, -1)
  assert.equal(simulate(40, 120, 27).end, 27)
  assert.equal(simulate(100, 120, 27).clear, 50)
  assert.equal(simulate(100, 120, 27).end, 0)
})
test('downstream saturation prevents recovery despite a bigger pool', () => {
  const { rate, queue } = scenarios[1]
  const { values, clear, end } = simulate(100, rate, queue)
  assert.equal(values.length, 61)
  assert.ok(end > queue)
  assert.equal(clear, -1)
})
test('decision requires full capacity information with 20% left free', () => {
  assert.equal(safety(100, 0, 80).known, false)
  assert.equal(safety(100, 725, NaN).ready, false)
  assert.equal(safety(100, 724, 80).ready, false)
  assert.deepEqual(safety(100, 725, 80), {
    need: 580,
    known: true,
    ready: true,
  })
})
test('each guided question links to an existing chapter and unknowns stay unknown', () => {
  answers.forEach((a) => {
    assert.equal(answer(a[0]), a)
    assert.ok(chapters[a[3]])
  })
  assert.equal(answer('is it safe to roll back?')[3], 6)
  assert.equal(answer('Postgres query duration')[3], 3)
  assert.match(answer('weather tomorrow')[2], /no evidence/)
})
