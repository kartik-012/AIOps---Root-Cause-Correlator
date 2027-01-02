import { useState } from 'react'
import original from './eval.json'
import comparisons from './comparison.json'
import { cohorts, impact, percent, percentile } from './model'
const labels = [
  'Decline',
  'Correlation',
  'Timeline',
  'Anomalies',
  'Dependencies',
  'Release',
  'Alternative',
  'Review',
  'History',
]
export function Accuracy() {
  const [miss, show] = useState(true)
  const [run, select] = useState('Original')
  const datasets = { Original: original, ...comparisons }
  const bench = datasets[run]
  const rows = bench.rows,
    correct = rows.filter((r) => r.actual === r.expected)
  const refusals = rows.filter((r) => !r.expected)
  return (
    <div className="st-grid">
      <section>
        <span className="st-tag">MiniLM · offline evaluation</span>
        <h2>{percent(correct.length / rows.length)} source selection</h2>
        <select
          aria-label="Evaluation run"
          value={run}
          onChange={(e) => select(e.target.value)}
        >
          {Object.keys(datasets).map((key) => (
            <option key={key}>{key}</option>
          ))}
        </select>
        <p>
          The alternate wording set improved from 102 to 153 of 170 with topic
          routing. Questions about refunds still matched the timeline. A later
          fix passed the repeated test. Both reruns are regression checks once
          reviewed.
        </p>
        <p>
          {correct.length} of {rows.length} correct ·{' '}
          {new Set(rows.map((r) => r.case)).size} synthetic cases × 10 fixed
          questions · p95 {percentile(rows, 'ms', 0.95)} ms including startup.
        </p>
        {labels.map((l, i) => {
          const set = rows.filter((r) => r.expected === i),
            ok = set.filter((r) => r.actual === i).length
          return (
            <div className="st-line" key={l}>
              <span>{l}</span>
              <progress max={set.length} value={ok} />
              {ok}/{set.length}
            </div>
          )
        })}
        <p>
          {refusals.filter((r) => !r.actual).length} of {refusals.length}{' '}
          correct refusals. {rows.filter((r) => r.expected && !r.actual).length}{' '}
          answerable requests declined.{' '}
          {rows.filter((r) => r.actual && r.actual !== r.expected).length}{' '}
          incorrect source selections.
        </p>
        <small>
          Measures first citation or refusal on constructed evidence. It cannot
          establish generated answer quality, generalization or accuracy in
          production. Repeated questions are correlated.
        </small>
        <p>Test digest · {bench.test.slice(0, 16)}</p>
      </section>
      <section>
        <h2>Question inspector</h2>
        <label>
          <input
            type="checkbox"
            checked={miss}
            onChange={(e) => show(e.target.checked)}
          />{' '}
          Misses only
        </label>
        {miss && rows.length === correct.length && (
          <p>No misses in this run. Clear the filter to view every question.</p>
        )}
        <div className="st-list">
          {rows
            .filter((r) => !miss || r.actual !== r.expected)
            .map((r, i) => (
              <article key={i}>
                <small>
                  {r.case} · {r.ms} ms
                </small>
                <p>{r.question}</p>
                <b>
                  {labels[r.actual]} · expected {labels[r.expected]}
                </b>
              </article>
            ))}
        </div>
      </section>
    </div>
  )
}
export function Reliability({ evidence }) {
  const [objective, set] = useState(0.995),
    [healthy, fix] = useState(false)
  const [journey, choose] = useState('Checkout')
  const sets = {
    Checkout: cohorts,
    'Sign-in': [
      {
        version: '2.1',
        regions: [
          ['US', 5000, 10],
          ['EU', 5000, 10],
        ],
        latency: 125,
      },
      {
        version: '2.2',
        regions: [
          ['US', 1000, 11],
          ['EU', 1000, 13],
        ],
        latency: 241,
      },
    ],
    Search: [
      {
        version: '7.6',
        regions: [
          ['US', 9000, 9],
          ['EU', 6000, 6],
        ],
        latency: 101,
      },
      {
        version: '7.7',
        regions: [
          ['US', 1800, 15],
          ['EU', 1200, 16],
        ],
        latency: 187,
      },
    ],
  }[journey]
  const m = impact(
    healthy
      ? [
          sets[0],
          {
            ...sets[1],
            latency: sets[0].latency,
            regions: sets[1].regions.map(([region, count]) => [
              region,
              count,
              Math.round(
                (count * sets[0].regions[0][2]) / sets[0].regions[0][1],
              ),
            ]),
          },
        ]
      : sets,
    objective,
  )
  return (
    <div className="st-grid">
      <section>
        <span className="st-tag">Journey / matched 5-minute window</span>
        <div className="st-flex">
          {['Checkout', 'Sign-in', 'Search'].map((n) => (
            <button
              key={n}
              aria-pressed={journey === n}
              onClick={() => {
                choose(n)
                fix(false)
              }}
            >
              {n}
            </button>
          ))}
        </div>
        <h2>{m.stop ? 'Pause rollout' : 'Within rollout limits'}</h2>
        <p>
          Pause when error rate rises by over 1 percentage point or p95 exceeds
          1.5× control.
        </p>
        {m.rows.map((c) => (
          <article key={c.version}>
            <div className="st-flex">
              <b>v{c.version}</b> {percent(c.count / m.count)} of traffic ·{' '}
              {c.latency} ms p95
            </div>
            <h3>
              {percent(c.rate)} errors · {c.lost} / {c.count}
            </h3>
            {c.regions.map(([name, count, lost]) => (
              <div className="st-line" key={name}>
                {name}
                <progress value={lost} max={count * 0.1} />
                {lost} of {count}
              </div>
            ))}
          </article>
        ))}
        <small>Regional bars use a 10% error ceiling.</small>
        <p>
          <button onClick={() => fix(!healthy)}>
            {healthy ? 'Replay outage' : 'Simulate recovery'}
          </button>{' '}
          {journey === 'Checkout' && (
            <button onClick={() => evidence('D12')}>View rollout D12</button>
          )}
        </p>
      </section>
      <section>
        <span className="st-tag">Reliability / sandbox</span>
        <h2>{m.lost} failed attempts</h2>
        <p>
          About {Math.round(m.excess)} excess failures. Subtract the failures
          expected at the stable error rate from the candidate total. This
          assumes comparable traffic. Retries prevent an exact customer count.
        </p>
        <p>
          Between {m.lost ? 1 : 0} and {m.lost} distinct customers if every
          failed attempt belongs to a customer.
        </p>
        <label>
          Success target{' '}
          <select value={objective} onChange={(e) => set(+e.target.value)}>
            {[0.99, 0.995, 0.999].map((n) => (
              <option key={n} value={n}>
                {percent(n)}
              </option>
            ))}
          </select>
        </label>
        <h2>{percent(m.used)} of error budget used</h2>
        <progress value={Math.min(m.used, 1)} max="1" />
        <p>
          {percent(m.success)} observed success.{' '}
          {Math.round(m.count * (1 - objective))} failures allowed in this
          window. {m.used > 1 ? 'Budget exceeded.' : 'Within target.'}
        </p>
        <small>
          Control and candidate are synthetic cohorts. Recovery projects the
          next window without rewriting the incident.
        </small>
      </section>
    </div>
  )
}
