import { AccountButton } from '../components/Accounts'
import { useState, useEffect, useRef } from 'react'
import {
  ArrowRight,
  ArrowLeft,
  Play,
  Pause,
  RotateCcw,
  Orbit, Layers,
  Sun,
  Moon,
  Download,
  MessageSquare,
  X,
  AudioLines,
  MoveUpRight,
} from 'lucide-react'
import {
  chapters,
  chapterAt,
  starts,
  offsets,
  alerts,
  clock,
  ms,
  spans,
  spread,
  simulate,
  safety,
  evidence,
  scenarios,
} from './model'
import { Copilot } from '../components/Copilot'
import Flux from './Flux'
import Network from './Network'
import './preview.css'

const pad = (n) => String(n).padStart(2, '0')
function Action({ children, onClick, ghost = false }) {
  return (
    <button className={'act ' + (ghost ? 'alt' : '')} onClick={onClick}>
      {children} <ArrowRight size={19} />
    </button>
  )
}
function Heading({ children, tag }) {
  return (
    <div className="scene-head">
      <h1>{children}</h1>
      <code>{tag}</code>
    </div>
  )
}
function Cover({ go, play, still }) {
  return (
    <div className="lead">
      <div className="stream">
        <Flux still={still} />
        <code>Payments &nbsp; / &nbsp; pool saturated</code>
        <small>
          Request flow &nbsp; / &nbsp; {alerts[0].at} — {alerts[2].at} UTC
        </small>
      </div>
      <div className="lead-copy">
        <code className="chip">
          <i /> Incident replay
        </code>
        <h1>
          {spread} seconds <span>to reach checkout.</span>
        </h1>
        <p>
          One change cut the payment connection limit by 60%. Follow the delay
          from the first Payments alert to the gateway and decide whether to
          roll back.
        </p>
        <div className="actions">
          <Action onClick={() => go(1)}>Start investigation</Action>
          <button className="act alt" onClick={play}>
            <Play size={16} fill="currentColor" />
            Play 30s preview
          </button>
        </div>
        <button className="textlink" onClick={() => go(1)}>
          Why {spread} seconds? <MoveUpRight size={15} />
        </button>
      </div>
    </div>
  )
}
function Signals({ go }) {
  const [offset, seek] = useState(spread)
  return (
    <>
      <Heading tag="08:29:40 – 08:30:50 UTC">
        Three services crossed their latency limits
      </Heading>
      <div className="duo">
        <div className="surface signalgrid">
          <div className="apart">
            <code>P95 latency</code>
            <code>{clock(offset)} UTC</code>
          </div>
          {alerts.map((a, j) => {
            const pct = ((offsets[j] + 20) / 70) * 100
            const points = Array.from({ length: 141 }, (_, k) => [
              (k / 140) * 700,
              k / 2 - 20 >= offsets[j]
                ? 28 + 10 * Math.sin(k * 0.67) + 6 * Math.cos(k * 1.23)
                : 86 + 3 * Math.sin(k * 0.47),
            ])
            return (
              <button
                key={a.name}
                className="wave"
                onClick={() => seek(offsets[j])}
              >
                <span>
                  {a.name}
                  <small>
                    {ms(a.base)} → {ms(a.peak)}
                  </small>
                </span>
                <div>
                  <svg viewBox="0 0 700 100" preserveAspectRatio="none">
                    <polyline
                      points={points.slice(0, pct * 1.4 + 1).join(' ')}
                    />
                    <polyline
                      className="warn"
                      points={points.slice(Math.round(pct * 1.4)).join(' ')}
                    />
                  </svg>
                  <i style={{ left: pct + '%' }}>
                    {j ? '+' + offsets[j] + 's' : 'First'}
                  </i>
                  <b style={{ left: ((offset + 20) / 70) * 100 + '%' }} />
                </div>
              </button>
            )
          })}
          <div className="replay-slider">
            −20s
            <input
              aria-label="Inspect alert time"
              type="range"
              min="-20"
              max="50"
              value={offset}
              onChange={(e) => seek(+e.target.value)}
            />
            +50s
          </div>
          <small>
            Each row uses its own scale. P95 is the time within which 95% of
            requests finished.
          </small>
        </div>
        <aside>
          <code className="accent">✳ &nbsp; Incident summary</code>
          <h2>{offsets.filter((s) => s <= offset).length} / 3 alerts</h2>
          <p>
            By {clock(offset)},{' '}
            {offset < 0
              ? 'no service had crossed its limit.'
              : alerts
                  .filter((_, j) => offsets[j] <= offset)
                  .map((a) => a.name)
                  .join(', ') + ' had crossed the limit.'}
          </p>
          <h3>Why {spread} seconds?</h3>
          <p>
            Payments alerted at {alerts[0].at}. Orders followed at +{offsets[1]}{' '}
            s and the gateway at +{spread} s. This gap measures how the
            simulated failure spread, not detection speed.
          </p>
          <strong>40 of 40 busy &nbsp; / &nbsp; 27 waiting at peak</strong>
          <Action onClick={() => go(2)}>Follow the affected path</Action>
        </aside>
      </div>
    </>
  )
}
function Trace({ go }) {
  const [idx, set] = useState(3)
  const [name, , duration, depth, note] = spans[idx]
  const parent = depth ? spans[depth - 1] : spans[0]
  return (
    <>
      <Heading tag="Trace 0f7e…c192 / 08:30:21 UTC">
        Where did the request spend its time?
      </Heading>
      <div className="surface waterfall">
        <div className="trace-row">
          <code>Span name</code>
          <div className="apart">
            {[0, 500, 1000, 1500, 2000].map((n) => (
              <small key={n}>{n}</small>
            ))}
          </div>
          <code>ms</code>
        </div>
        {spans.map(([n, start, d, l], i) => (
          <button
            className="trace-row"
            key={n}
            aria-pressed={idx === i}
            onClick={() => set(i)}
          >
            <span style={{ '--level': l }}>
              {l > 0 ? '↳ ' : ''}
              {n}
            </span>
            <div>
              <i style={{ left: start / 20 + '%', width: d / 20 + '%' }} />
            </div>
            <b>{d.toLocaleString('en-US')}</b>
          </button>
        ))}
      </div>
      <div className="trace-note">
        <div>
          <code>{name}</code>
          <h2>{((duration / parent[2]) * 100).toFixed(1)}%</h2>
          <small>of {parent[0]} · one sampled request</small>
        </div>
        <div>
          <code className="accent">✳ &nbsp; AI review</code>
          <p>{note}</p>
        </div>
        <Action onClick={() => go(4)}>Compare explanations</Action>
      </div>
    </>
  )
}
function Review({ go }) {
  const [idx, set] = useState(0)
  return (
    <>
      <Heading tag="AI review / 3 hypotheses">
        What changed in Payments?
      </Heading>
      <div className="duo">
        <div>
          <div className="surface diff">
            <code>Deployment #4821 &nbsp; / &nbsp; 08:29:54 UTC</code>
            <p>payments/config.yaml</p>
            <pre>42 − max_connections: 100</pre>
            <pre>42 + max_connections: 40</pre>
            <small>6 seconds before the first alert</small>
          </div>
          <code>Evidence / select a source</code>
          {evidence.map(([a, b, n], i) => (
            <button className="prooflink" key={a} onClick={() => go(n)}>
              <strong>
                0{i + 1} &nbsp; {a}
              </strong>
              <span>{b}</span>
              <ArrowRight size={17} />
            </button>
          ))}
        </div>
        <aside>
          <code className="accent">✳ &nbsp; AI assessment</code>
          <h3>
            {['Pool limit reduced', 'Leaked connections', 'Slow query'][idx]}
          </h3>
          <p>
            {
              [
                'The change preceded the queue. The connection wait dominates the trace.',
                'A leak can also exhaust the pool. Look for long-lived connections that remain checked out after requests end.',
                'This query took only 12 ms. Sample other queries and check lock waits before ruling out contention.',
              ][idx]
            }
          </p>
          {['Lower pool limit', 'Connection leak', 'Slow database query'].map(
            (v, i) => (
              <button
                className="hyp"
                key={v}
                aria-pressed={i === idx}
                onClick={() => set(i)}
              >
                {v}
                <small>
                  {['Best supported', 'Still possible', 'Weak evidence'][i]}
                </small>
              </button>
            ),
          )}
          <p>
            Test the change with the same workload. If the queue persists,
            inspect connection lifetimes.
          </p>
          <Action onClick={() => go(5)}>Compare recovery options</Action>
        </aside>
      </div>
    </>
  )
}
function Replay({ go, lab, setLab }) {
  const { limit, queue, rate, target } = lab
  const a = simulate(limit, rate, queue),
    b = simulate(target, rate, queue)
  const max = Math.max(queue, a.end, b.end, 30)
  return (
    <>
      <Heading tag="What-if lab / 60 seconds">
        Would restoring the limit clear the queue?
      </Heading>
      <div className="duo">
        <div>
          <div className="actions">
            {scenarios.map((s) => (
              <button
                key={s.name}
                className="preset"
                aria-pressed={lab.name === s.name}
                onClick={() => setLab({ ...s, target: 100 })}
              >
                {s.name}
              </button>
            ))}
          </div>
          <div className="surface compare">
            <div className="apart">
              <code>Waiting requests</code>
              <small>Peak scale {max}</small>
            </div>
            <svg
              key={[limit, rate, target].join('-')}
              viewBox="0 0 600 200"
              preserveAspectRatio="none"
              role="img"
              aria-label={'Queue ends at ' + a.end + ' versus ' + b.end}
            >
              {[a, b].map((s, i) => (
                <polyline
                  key={i}
                  points={s.values
                    .map((v, j) => [j * 10, 195 - (v / max) * 190])
                    .join(' ')}
                />
              ))}
            </svg>
            <div className="apart">
              {[0, 10, 20, 30, 40, 50, 60].map((n) => (
                <small key={n}>{n}s</small>
              ))}
            </div>
            <div className="apart">
              <b>A · Keep {limit}</b>
              <strong>B · Test {target}</strong>
            </div>
          </div>
          <small>
            Model: each connection serves 3 requests/s, capped at 120.54
            requests/s downstream. Both runs start with {queue} waiting.
          </small>
        </div>
        <aside>
          <code className="accent">Simulated outcome</code>
          <h2>{b.clear < 0 ? 'Still queued' : b.clear + ' seconds'}</h2>
          <p>
            {b.clear < 0
              ? 'The queue remains after one minute. Check the downstream limit and incoming load.'
              : 'Time to clear the queue in run B. Verify spare database capacity before any rollout.'}
          </p>
          <div className="apart">
            <span>Waiting at 60 s</span>
            <strong>
              A: {a.end} &nbsp; B: {b.end}
            </strong>
          </div>
          {[
            ['target', 'Pool limit B', 10, 150],
            ['rate', 'Requests / second', 60, 180],
          ].map(([k, l, min, max]) => (
            <label key={k}>
              <span className="apart">
                {l}
                <b>{lab[k]}</b>
              </span>
              <input
                type="range"
                min={min}
                max={max}
                step="5"
                value={lab[k]}
                onChange={(e) =>
                  setLab({ ...lab, [k]: +e.target.value, name: '' })
                }
              />
            </label>
          ))}
          <Action onClick={() => go(6)}>Review rollout plan</Action>
        </aside>
      </div>
    </>
  )
}

function Decision({ lab, go }) {
  const [budget, setBudget] = useState(''),
    [other, setOther] = useState('80')
  const { known, need, ready } = safety(
    lab.target,
    +budget,
    other === '' ? NaN : +other,
  )
  const result = simulate(lab.target, lab.rate, lab.queue)
  const safe = ready && result.clear !== -1
  const title = safe
    ? 'Ready for human review'
    : result.clear < 0
      ? 'Hold rollout: queue persists'
      : known
        ? 'Hold rollout: insufficient capacity'
        : 'Hold rollout until capacity is verified'
  function save() {
    const markdown = [
      '# INC-4821 / Simulation only',
      'No production action taken.',
      title,
      ...alerts.map((a) => a.name + ' alert at ' + a.at + ' UTC'),
      'Reference trace: 1320 ms waiting for a connection vs 12 ms query.',
      'Hypothesis: pool limit cut from 100 to 40. Connection leak remains possible.',
      'Scenario: ' +
        lab.rate +
        ' requests/s, ' +
        lab.queue +
        ' queued. Pool ' +
        lab.limit +
        ' vs ' +
        lab.target +
        '.',
      'Queue at 60s: ' +
        simulate(lab.limit, lab.rate, lab.queue).end +
        ' vs ' +
        result.end,
      'Database budget: ' +
        (known
          ? budget +
            ' total, ' +
            other +
            ' reserved, ' +
            need +
            ' needed in total'
          : 'unverified'),
      'Require operator approval. Test 5% first. Revert if connection usage exceeds 80% or checkout errors exceed 1% for 60 seconds.',
    ].join('\n\n')
    const url = URL.createObjectURL(
      new Blob([markdown], { type: 'text/markdown' }),
    )
    const a = document.createElement('a')
    a.href = url
    a.download = 'INC-4821-simulation.md'
    a.click()
    setTimeout(() => URL.revokeObjectURL(url), 1000)
  }
  return (
    <>
      <Heading tag="Approval pending">{title}</Heading>
      <div className="duo">
        <div>
          <code>Proposed change / simulation only</code>
          <h3>Test a limit of {lab.target} on one replica</h3>
          <p>
            All five replicas could use {lab.target * 5} connections. Reserve
            20% headroom and include other workloads in the capacity check.
          </p>
          <div className="budget">
            {[
              ['Database limit', budget, setBudget],
              ['Other workloads', other, setOther],
            ].map(([n, v, set]) => (
              <label key={n}>
                {n}
                <input
                  type="number"
                  min="0"
                  placeholder="Enter capacity"
                  value={v}
                  onChange={(e) => set(e.target.value)}
                />
              </label>
            ))}
          </div>
          <div className="checkline">
            01 · Capacity check{' '}
            <b>
              {known
                ? need + ' / ' + budget + (ready ? ' · Pass' : ' · Hold')
                : 'Pending'}
            </b>
          </div>
          <div className="checkline">
            02 · Route 5% to a canary{' '}
            <b>{safe ? 'Awaiting approval' : 'Blocked'}</b>
          </div>
          <div className="checkline">
            03 · Observe for five minutes <b>Blocked</b>
          </div>
          <div className="actions">
            <Action ghost onClick={() => go(5)}>
              Edit replay
            </Action>
            <button className="act" onClick={save}>
              Export review <Download size={17} />
            </button>
          </div>
        </div>
        <aside className="surface">
          <code className="caution">No change applied</code>
          <h3>Canary stop conditions</h3>
          <p>
            Revert the test replica if either condition persists for 60 seconds.
          </p>
          <div className="checkline">
            <b>Over 80%</b> Database connections in use
          </div>
          <div className="checkline">
            <b>Over 1%</b> Checkout error rate
          </div>
          <p>
            The on-call engineer reviews the budget before any traffic moves.
            This replay cannot change infrastructure.
          </p>
          <Action ghost onClick={() => go(0)}>
            Restart investigation
          </Action>
        </aside>
      </div>
    </>
  )
}
function Assistant({ close, go }) {
  const ref = useRef(null)
  useEffect(() => {
    const node = ref.current
    node.showModal()
    return () => node.close()
  }, [])
  return (
    <dialog className="helper" ref={ref} onCancel={close}>
      <div className="apart">
        <code>✳ &nbsp; Incident copilot</code>
        <button aria-label="Close assistant" onClick={close}>
          <X />
        </button>
      </div>
      <h3>Ask about INC-4821</h3>
      <Copilot preview offline={import.meta.env.MODE === 'continuity'} jump={chapter=>{close();go(chapter)}} />
    </dialog>
  )
}
export default function Preview({ still, toggle, training = false }) {
  const [light, theme] = useState(false),
    [help, open] = useState(false)
  const [lab, setLab] = useState({ ...scenarios[0], target: 100 })
  const [time, setTime] = useState(spread),
    [t, seek] = useState(() => starts[Number(location.hash.split('/')[1])] || 0),
    [running, run] = useState(false),
    [speed, setSpeed] = useState(1)
  const page = chapterAt(t)
  const scroll = () => window.scrollTo({ top: 0, behavior: 'instant' })
  function go(n) {
    run(false)
    seek(starts[n])
    scroll()
    if (n === 0) {
      setLab({ ...scenarios[0], target: 100 })
      setTime(spread)
    }
  }
  useEffect(() => {
    if (!running) return
    let last = performance.now()
    const id = setInterval(() => {
      const now = performance.now()
      const dt = (now - last) / 1000
      last = now
      seek((prev) => Math.min(30, prev + dt * speed))
    }, 100)
    function hide() {
      if (document.hidden) run(false)
    }
    document.addEventListener('visibilitychange', hide)
    return () => {
      clearInterval(id)
      document.removeEventListener('visibilitychange', hide)
    }
  }, [running, speed])
  useEffect(() => {
    if (t >= 30) run(false)
  }, [t])
  useEffect(() => {
    if (running) scroll()
  }, [page, running])
  function play() {
    if (running) {
      pause()
      return
    }
    if (t >= 30) go(0)
    run(true)
  }
  const cursor = running
    ? Math.round(-6 + 31 * Math.min(1, Math.max(0, (t - starts[2]) / 3)))
    : time
  function pause() {
    if (running) {
      if (page === 2) setTime(cursor)
      run(false)
    }
  }
  return (
    <div
      className={
        'investigation' + (still ? ' quiet' : '') + (light ? ' bright' : '')
      }
    >
      <div className="case-frame">
        <header className="case-header">
          <button className="wordmark" onClick={() => go(0)}>
            <i />
            AIOps <span>Root Cause Correlator</span>
          </button>
          <code>AI Preview &nbsp; / &nbsp; INC-4821</code>
          <div className="case-tools">
            <button title="Investigate saved incidents" aria-label="Investigate saved incidents" onClick={()=>{ location.hash='#investigate' }}><Layers /></button>
            <AccountButton />
            <code className="status">
              <i />
              Simulation
            </code>
            <button
              title="Toggle theme"
              aria-label="Toggle theme"
              onClick={() => theme(!light)}
            >
              {light ? <Moon /> : <Sun />}
            </button>
            <button
              title={still ? 'Enable animations' : 'Reduce motion'}
              aria-label={still ? 'Enable animations' : 'Reduce motion'}

              onClick={() => toggle(!still)}
            >
              <Orbit />
            </button>
            <button
              title="Ask about this incident"
              aria-label="Ask about this incident"
              onClick={() => {
                pause()
                open(true)
              }}
            >
              <MessageSquare />
            </button>
            <a href={training ? "#investigate" : "#console"}>
              {training ? 'Investigate' : 'Open console'} <MoveUpRight size={16} />
            </a>
          </div>
        </header>
        <section
          key={page}
          className="case-stage"
          onPointerDown={pause}
          onKeyDown={pause}
        >
          {page === 0 && (
            <Cover
              go={go}
              play={() => {
                seek(0)
                run(true)
              }}
              still={still}
            />
          )}
          {page === 1 && <Signals go={go} />}
          {page === 2 && (
            <>
              <Heading tag={clock(cursor) + ' UTC / Service map'}>
                The delay spread upstream
              </Heading>
              <div className="duo">
                <Network time={cursor} setTime={setTime} still={still} />
                <aside>
                  <code className="caution">Failure propagation</code>
                  <h2>
                    {cursor < 0
                      ? 'Healthy'
                      : cursor < 12
                        ? 'Payments'
                        : cursor < spread
                          ? 'Orders'
                          : 'API gateway'}
                  </h2>
                  <p>
                    Orders calls Payments and waits. Then the gateway waits for
                    Orders. Drag the timeline or select a service to inspect it.
                  </p>
                  <code>Request direction</code>
                  <strong>Gateway → Orders → Payments</strong>
                  <code>Alert order</code>
                  <strong>Payments → Orders → Gateway</strong>
                  <Action onClick={() => go(3)}>Inspect a slow request</Action>
                </aside>
              </div>
            </>
          )}
          {page === 3 && <Trace go={go} />}
          {page === 4 && <Review go={go} />}
          {page === 5 && <Replay lab={lab} setLab={setLab} go={go} />}
          {page === 6 && <Decision lab={lab} go={go} />}
        </section>
        <footer className="case-footer">
          <div className="transport">
            <button
              onClick={play}
              aria-label={running ? 'Pause' : 'Play preview'}
            >
              {running ? <Pause /> : t >= 30 ? <RotateCcw /> : <Play />}
            </button>
            <code>00:{pad(Math.floor(t))} / 00:30</code>
            <input
              aria-label="Preview position"
              type="range"
              min="0"
              max="30"
              step=".1"
              value={t}
              onChange={(e) => {
                pause()
                seek(+e.target.value)
              }}
            />
            <button
              onClick={() => setSpeed(speed === 2 ? 0.5 : speed * 2)}
              title="Change playback speed"
            >
              {speed}×
            </button>
            <button
              onClick={() => {
                pause()
                open(true)
              }}
            >
              <AudioLines /> Ask copilot
            </button>
          </div>
          <nav aria-label="Preview chapters">
            {chapters.map((ch, i) => (
              <button
                key={ch}
                aria-current={page === i ? 'step' : undefined}
                onClick={() => go(i)}
              >
                <small>{pad(i + 1)}</small>
                {ch}
              </button>
            ))}
            <div className="jump">
              <button
                aria-label="Previous"
                disabled={!page}
                onClick={() => go(page - 1)}
              >
                <ArrowLeft />
              </button>
              <button aria-label="Next" onClick={() => go((page + 1) % 7)}>
                <ArrowRight />
              </button>
            </div>
          </nav>
        </footer>
      </div>
      {help && <Assistant go={go} close={() => open(false)} />}
    </div>
  )
}
