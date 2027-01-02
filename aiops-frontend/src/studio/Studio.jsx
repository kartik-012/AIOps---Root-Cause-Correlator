import Response from './Response'
import { dispatch, initial as initialResponse } from './dispatch'
import { useReducer, useEffect, useRef, useState } from 'react'
import {
  Orbit,
  ArrowUpRight,
  Command,
  Play,
  Pause,
  Download,
  Activity,
  ArrowLeft,
  ChevronRight,
  GitBranch,
  Clock3,
  ScanLine,
  Radio,
  PanelRight,
  Search,
  BookOpen,
  ShieldCheck,
} from 'lucide-react'
import { signals } from '../investigate/model'
import {
  playback,
  compareGraph,
  demo,
  graph,
  ranked,
  verdict,
  cluster,
  similar,
  percent,
  importRows,
  cohorts,
  impact,
} from './model'
import WarRoom from './WarRoom'
import Metadata from './Metadata'
import Network from './Network'
import { Accuracy, Reliability } from './Metrics'
import './studio.css'

const repo =
  'https://github.com/kartik-012/AIOps---Root-Cause-Correlator/blob/deploy/aiops-free/'
function save(name, object) {
  const a = document.createElement('a')
  a.href = URL.createObjectURL(
    new Blob([JSON.stringify(object, null, 2)], { type: 'application/json' }),
  )
  a.download = name + '.json'
  a.click()
  setTimeout(() => URL.revokeObjectURL(a.href), 2000)
}
function Loader({ apply }) {
  const [preview, set] = useState([]),
    [error, report] = useState('')
  return (
    <section>
      <h2>Replay a dataset</h2>
      <p>
        Use an OTLP JSON trace export or a sanitized JSON array of alerts, spans
        and changes. OTLP start times are grouped by second. Only normalized
        fields are retained. Nothing is uploaded. A new import replaces the
        current local view.
      </p>
      <button onClick={() => save('incident-sample', demo)}>
        Download example
      </button>
      <p>
        <input
          type="file"
          aria-label="Choose JSON"
          accept=".json"
          onChange={async (e) => {
            const file = e.target.files[0]
            report('')
            set([])
            if (!file) return
            try {
              if (file.size > 150000) throw Error('Limit 150 KB.')
              set(importRows(JSON.parse(await file.text())))
            } catch (err) {
              report(err instanceof SyntaxError ? 'Invalid JSON.' : err.message)
            }
          }}
        />
      </p>
      <p role="status">{error}</p>
      {!!preview.length && (
        <>
          <p>
            {preview.length} distinct events ·{' '}
            {new Set(preview.map((r) => r.name)).size} services
          </p>
          {preview.slice(0, 5).map((r) => (
            <p key={r.id}>
              {r.id} · {r.name} · +{r.t}s · {r.label}
            </p>
          ))}
          <button className="st-primary" onClick={() => apply(preview)}>
            Open local replay
          </button>
        </>
      )}
    </section>
  )
}
function Showcase({ go, seek, log, start, runs, finish, featured }) {
  return (
    <div className="st-grid">
      <section>
        <span className="st-tag">03:00 / Interview walkthrough</span>
        <h2>From a failed charge to a safe decision</h2>
        {featured ? (
          [
            ['00:00', 'Inspect the 892 ms charge span', () => seek('T81')],
            [
              '00:35',
              'Replay all alerts and challenge the lead',
              () => seek('A18'),
            ],
            ['01:10', 'Compare control and canary', () => go('Releases')],
            [
              '01:45',
              'Propose, review and verify in isolation',
              () => go('War room'),
            ],
            [
              '02:30',
              'Explain a missed Copilot citation',
              () => go('AI accuracy'),
            ],
          ].map(([t, label, fn]) => (
            <button key={t} className="st-row" onClick={fn}>
              <small>{t}</small>
              {label}
              <ChevronRight />
            </button>
          ))
        ) : (
          <p>Open the checkout sample to run the scored walkthrough.</p>
        )}
        {featured && (
          <>
            <p>
              {new Set(log).size} distinct interactions ·{' '}
              {Math.floor((Date.now() - start) / 1000)}s since opening this run
            </p>
            <button onClick={finish}>Save score and begin again</button>
            {runs.map((r, i) => (
              <article key={i}>
                {r.score}/5 checkpoints · {r.time}s ·{' '}
                {r.log.join(' / ') || 'No evidence opened'}
              </article>
            ))}
          </>
        )}
      </section>
      <section>
        <span className="st-tag">Engineering evidence</span>
        <h2>What runs where</h2>
        <p>
          The public workspace replays synthetic evidence locally. Ranking uses
          inspectable rules. AI results come from a separate offline MiniLM run.
          Signed-in deployments use PostgreSQL and the existing Copilot.
        </p>
        <p>
          Existing loopback benchmark · 24 concurrent clients, 480 read
          requests, p95 432 ms, p99 496 ms, zero HTTP failures. This excludes
          login, writes and inference.
        </p>
        <p>
          Public recovery access cannot take over production writes. Independent
          assessment and automatic cross-provider recovery are open.
        </p>
        {[
          'docs/STUDIO.md',
          'docs/ROADMAP.md',
          'docs/investigation-load.json',
          'docs/MULTICLOUD.md',
          'scripts/score_studio.py',
        ].map((p) => (
          <a
            className="st-row"
            key={p}
            href={repo + p}
            target="_blank"
            rel="noreferrer"
          >
            {p}
            <ArrowUpRight />
          </a>
        ))}
      </section>
    </div>
  )
}
export default function Studio({
  initial,
  still,
  toggle,
  railway,
  member,
  sample,
  refresh,
  endpoint,
  exit,
}) {
  const [response, send] = useReducer(dispatch, null, initialResponse)
  const [custom, load] = useState(null)
  const [source] = useState(() =>
    initial
      ? signals(initial.incident).map((r) => ({
          id: String(r.id),
          t: r.offset,
          name: r.name,
          label: r.metric_type,
          z: Number(r.z_score),
          time: r.detected_at,
        }))
      : demo,
  )
  const stored = initial?.team?.casebook?.graph
  const resolveEdges = (items) => {
    const ids = new Map(
      initial.incident.affected_services.map((s) => [
        s.service_id,
        s.service_name,
      ]),
    )
    if (initial.incident.root_cause_service_id)
      ids.set(
        initial.incident.root_cause_service_id,
        initial.incident.root_cause_service_name,
      )
    for (const r of signals(initial.incident)) ids.set(r.service_id, r.name)
    return (items || []).map((e) => [
      ids.get(e.from) || e.from,
      ids.get(e.to) || e.to,
    ])
  }
  const [sessionGraph] = useState(() =>
    initial ? resolveEdges(initial.assessment?.edges) : graph,
  )
  const snapshot = stored ? resolveEdges(stored.edges) : sessionGraph
  const [saved, saveQueries] = useState([])
  const featured = !initial && !custom,
    practice = !initial || sample
  const [delayed, delay] = useState(false),
    [compare, compareNow] = useState(false)
  const all = featured ? playback(source, delayed) : custom || source
  const currentEdges = featured
    ? [...graph.filter(([, b]) => b !== 'Risk'), ['Checkout', 'Risk']]
    : initial
      ? resolveEdges(initial.assessment?.edges)
      : snapshot
  const edges = custom ? [] : compare ? currentEdges : snapshot
  const delta = compareGraph(snapshot, currentEdges)
  const nodes = [
    ...new Set([
      ...(custom ? [] : [...snapshot.flat(), ...currentEdges.flat()]),
      ...all.map((r) => r.name),
    ]),
  ]
  const end = all.at(-1)?.t || 0
  const [at, time] = useState(end),
    [playing, play] = useState(false),
    [challenge, test] = useState(false)
  const [selected, pick] = useState(featured ? 'Payments' : nodes[0]),
    [focus, mark] = useState(null),
    [split, separate] = useState(false)
  const [view, change] = useState('Investigate'),
    [side, tab] = useState('Causes'),
    [detail, show] = useState(true)
  const [query, search] = useState(''),
    palette = useRef(null)
  const [log, record] = useState([]),
    [start, begin] = useState(Date.now),
    [runs, score] = useState([]),
    [run, reset] = useState(0)
  const rows = all.filter((r) => r.t <= at),
    list = ranked(rows, challenge && at >= 11),
    lead = verdict(list)
  const active = new Set(rows.filter((r) => r.z).map((r) => r.name))
  const id = initial?.incident.id || (custom ? 'LOCAL' : 'INC-2841')
  const matches = initial
    ? (initial.resolved_matches || initial.previous || []).filter(
        (p) => p.resolved && !p.flagged,
      )
    : featured
      ? similar(rows)
      : []
  const views = [
    'Investigate',
    ...(featured ? ['Releases', 'Response'] : []),
    'Case history',
    'War room',
    'AI accuracy',
    ...(!initial ? ['Showcase', 'Import'] : []),
  ]
  const track = (x) => record((l) => [...l.slice(-199), x])
  function go(v) {
    change(v)
    play(false)
    track(v)
    palette.current?.close()
    if (exit) document.querySelector('.st-overlay')?.scrollTo(0, 0)
    else window.scrollTo(0, 0)
  }
  function seek(key) {
    const r = all.find((x) => x.id === key)
    if (!r) return
    go('Investigate')
    time(r.t)
    pick(r.name)
    mark(key)
    show(true)
    tab('Evidence')
    track(key)
  }
  function restart(data) {
    send({ type: 'reset' })
    compareNow(false)
    delay(false)
    saveQueries([])
    load(data)
    time((data || source).at(-1)?.t || 0)
    pick(data ? data[0].name : 'Payments')
    mark(null)
    test(false)
    tab('Causes')
    go('Investigate')
    record([])
    begin(Date.now())
    reset((n) => n + 1)
  }
  function finish() {
    score((rs) =>
      [
        {
          time: Math.round((Date.now() - start) / 1000),
          score: [
            'T81',
            'Challenge',
            'Releases',
            'Verify',
            'AI accuracy',
          ].filter((x) => log.includes(x)).length,
          log: [...new Set(log)],
        },
        ...rs,
      ].slice(0, 4),
    )
    restart(null)
  }
  useEffect(() => {
    if (!playing) return
    const timer = setInterval(
      () => time((t) => Math.min(end, t + Math.max(1, Math.ceil(end / 30)))),
      600,
    )
    return () => clearInterval(timer)
  }, [playing, end])
  useEffect(() => {
    if (at >= end) play(false)
  }, [at, end])
  useEffect(() => {
    const key = (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault()
        search('')
        palette.current?.showModal()
      }
    }
    window.addEventListener('keydown', key)
    return () => window.removeEventListener('keydown', key)
  }, [])
  const commands = [
    ...views.map((v) => [v, () => go(v)]),
    ...nodes.map((n) => [
      'Service · ' + n,
      () => {
        go('Investigate')
        pick(n)
        show(true)
        tab('Evidence')
      },
    ]),
    ...all.map((r) => [r.id + ' · ' + r.label, () => seek(r.id)]),
  ]
  const groups = split ? rows.map((r) => [r]) : cluster(rows)
  const stats = featured ? impact(cohorts) : null
  const signal = rows.find((r) => r.id === focus && r.name === selected)
  const live = railway
    ? 'https://aiops-recovery-012-e5e1a3.web.app/'
    : '#connect'
  return (
    <main
      className={
        'studio' + (exit ? ' st-overlay' : '') + (still ? ' st-still' : '')
      }
    >
      <div className="st-body">
        <header>
          <div className="st-flex st-brand">
            <Orbit /> AIOps <span>/</span> Incident Studio
          </div>
          <div className="st-flex">
            {exit ? (
              <button onClick={exit}>
                <ArrowLeft />
                Back to case
              </button>
            ) : (
              <>
                <a href="#investigate">Library</a>
                <a href="#preview">Replay</a>
                <a href={live}>
                  Live <ArrowUpRight />
                </a>
              </>
            )}
            <button
              onClick={() => {
                search('')
                palette.current.showModal()
              }}
              aria-label="Search commands"
            >
              <Search />
              <Command /> K
            </button>
          </div>
        </header>
        <dialog ref={palette}>
          <div className="st-flex">
            <input
              maxLength={80}
              value={query}
              autoFocus
              onChange={(e) => search(e.target.value)}
              aria-label="Search studio"
              placeholder="Find a service or action"
            />
            <button onClick={() => palette.current.close()}>Close</button>
            <button
              disabled={!query.trim() || saved.includes(query.trim())}
              onClick={() => saveQueries([query.trim(), ...saved].slice(0, 8))}
            >
              Save search
            </button>
            {saved.map((q) => (
              <div key={q}>
                <button onClick={() => search(q)}>{q}</button>
                <button
                  aria-label={'Remove ' + q}
                  onClick={() => saveQueries(saved.filter((v) => v !== q))}
                >
                  ×
                </button>
              </div>
            ))}
            <small>Saved for this view only</small>
          </div>
          {commands
            .filter(([name]) =>
              name.toLowerCase().includes(query.toLowerCase()),
            )
            .map(([name, fn], i) => (
              <button className="st-row" key={i} onClick={fn}>
                {name}
                <ChevronRight />
              </button>
            ))}
        </dialog>
        <div className="st-title">
          <div>
            <span className="st-tag">
              <Radio />{' '}
              {custom
                ? 'Local import'
                : practice
                  ? 'Synthetic exercise'
                  : 'Saved investigation'}{' '}
              / {id.slice(0, 14)}
            </span>
            <h1>
              {featured
                ? 'Checkout degradation'
                : custom
                  ? 'Imported signals'
                  : initial.incident.root_cause_type?.replaceAll('_', ' ') ||
                    'Incident analysis'}
            </h1>
          </div>
          <div className="st-flex">
            {custom && (
              <button onClick={() => restart(null)}>Restore sample</button>
            )}
            {toggle && (
              <button onClick={() => toggle(!still)}>
                {still ? 'Enable motion' : 'Reduce motion'}
              </button>
            )}
            {practice && (
              <button
                aria-label="Export replay"
                onClick={() =>
                  save('incident-replay', {
                    id,
                    at,
                    rows,
                    edges,
                    snapshot: custom ? [] : snapshot,
                    delayed,
                    compare,
                    challenge,
                    list,
                    lead,
                    stats,
                  })
                }
              >
                <Download />
              </button>
            )}
            {featured && (
              <button className="st-primary" onClick={() => go('Showcase')}>
                <BookOpen />
                Walkthrough
              </button>
            )}
          </div>
        </div>
        <nav>
          {views.map((v) => (
            <button key={v} aria-pressed={view === v} onClick={() => go(v)}>
              {v}
            </button>
          ))}
        </nav>
        <div hidden={view !== 'Investigate'}>
          <div className="st-stats">
            {[
              [
                Activity,
                'Alerting services',
                active.size + ' / ' + nodes.length,
              ],
              [Clock3, 'Replay clock', '+' + Number(at.toFixed(2)) + 's'],
              [ScanLine, 'Leading signal', lead],
              [
                GitBranch,
                featured ? '5 min · failed attempts' : 'Recorded alerts',
                featured ? stats.lost : rows.filter((r) => r.z).length,
              ],
            ].map(([Icon, label, value]) => (
              <div key={label}>
                <small>
                  <Icon />
                  {label}
                </small>
                <strong>{value}</strong>
              </div>
            ))}
          </div>
          <div className={'st-grid' + (detail ? '' : ' st-wide')}>
            <section className="st-stage">
              <div className="st-flex">
                <h2>Service time machine</h2>
                <button
                  aria-label="Toggle evidence panel"
                  onClick={() => show(!detail)}
                >
                  <PanelRight />
                </button>
              </div>
              <p>
                {custom
                  ? 'No dependency data'
                  : featured
                    ? compare
                      ? 'Current · checkout / v4.9'
                      : 'Snapshot · checkout / v4.8'
                    : compare
                      ? 'Current dependencies'
                      : stored
                        ? 'Captured ' + new Date(stored.at).toLocaleString()
                        : 'Session snapshot'}{' '}
                · Drag to rotate
              </p>
              {(featured || stored) && (
                <div className="st-flex">
                  <button
                    aria-pressed={compare}
                    onClick={() => compareNow(!compare)}
                  >
                    {compare ? 'Show incident snapshot' : 'Compare current map'}
                  </button>
                  {compare && (
                    <small>
                      Added{' '}
                      {delta.added.map((e) => e.join(' → ')).join(', ') ||
                        'none'}{' '}
                      · removed{' '}
                      {delta.removed.map((e) => e.join(' → ')).join(', ') ||
                        'none'}
                      . Alerts stay historical.
                    </small>
                  )}
                </div>
              )}
              <Network
                nodes={nodes}
                edges={edges}
                rows={rows}
                selected={selected}
                pick={(n) => {
                  pick(n)
                  show(true)
                  tab('Evidence')
                  mark(null)
                }}
                motion={!still && playing}
              />
              <div className="st-player">
                <button
                  aria-label={playing ? 'Pause' : 'Play replay'}
                  onClick={() => {
                    if (at >= end) time(0)
                    play(!playing)
                  }}
                  disabled={!end}
                >
                  {playing ? <Pause /> : <Play />}
                </button>
                <input
                  type="range"
                  aria-label="Replay time"
                  min="0"
                  max={end || 1}
                  disabled={!end}
                  step="any"
                  value={at}
                  onChange={(e) => {
                    time(+e.target.value)
                    play(false)
                  }}
                />
                <small>
                  +{Number(at.toFixed(1))} / {Number(end.toFixed(1))}s
                </small>
              </div>
              <div className="st-flex st-chips">
                {all.map((r) => (
                  <button
                    key={r.id}
                    aria-pressed={r.id === signal?.id}
                    onClick={() => seek(r.id)}
                    title={r.name + ' · ' + r.label}
                  >
                    {r.id.slice(0, 5)} +{Number(r.t.toFixed(1))}s
                  </button>
                ))}
              </div>
              <small>
                {featured
                  ? delayed
                    ? 'Collector order · A14 is 10s late. The clock starts at rollout.'
                    : '19s spans rollout D12 to edge alert A18. The first alert is at +7s.'
                  : 'Time is relative to the first record.'}
              </small>
            </section>
            {detail && (
              <section>
                <div className="st-flex">
                  {['Causes', 'Evidence', 'Quality'].map((t) => (
                    <button
                      key={t}
                      aria-pressed={side === t}
                      onClick={() => tab(t)}
                    >
                      {t}
                    </button>
                  ))}
                </div>
                {side === 'Causes' && (
                  <>
                    <h2>Competing causes</h2>
                    <small>Rule-based evidence score · ties remain open</small>
                    {!list.length && (
                      <p>
                        Insufficient alerts. Check the trace and wait for
                        independent service measurements.
                      </p>
                    )}
                    {list.map(({ name, score, checks }, i) => (
                      <details key={name} open={i === 0}>
                        <summary>
                          {i + 1}　{name}
                          <b>{score} pts</b>
                        </summary>
                        {checks.map(([n, r, msg], j) =>
                          r ? (
                            <button
                              className="st-row"
                              key={j}
                              onClick={() => seek(r.id)}
                            >
                              <small>+{r.t}s</small>
                              {msg}
                              <b>{n ? '+' + n : '0'}</b>
                            </button>
                          ) : (
                            <p key={j}>
                              {msg} ({n})
                            </p>
                          ),
                        )}
                        <p>Missing · independent client measurements</p>
                      </details>
                    ))}
                    {featured && at >= 11 && (
                      <article>
                        <span className="st-tag">Challenge the ranking</span>
                        <p>
                          Would slow writes on unrelated clients point to
                          Ledger?
                        </p>
                        <button
                          aria-pressed={challenge}
                          onClick={() => {
                            test(!challenge)
                            track('Challenge')
                          }}
                        >
                          {challenge
                            ? 'Remove what-if'
                            : 'Simulate corroboration'}
                        </button>
                        {challenge && (
                          <p>
                            Hypothetical only · Ledger +7, Payments −3. The
                            original alerts are unchanged.
                          </p>
                        )}
                      </article>
                    )}
                  </>
                )}
                {side === 'Evidence' && (
                  <>
                    <h2>{selected}</h2>
                    {signal && (
                      <p className="st-tag">
                        {signal.id} / +{signal.t}s / {signal.label}
                      </p>
                    )}
                    {rows
                      .filter((r) => r.name === selected)
                      .map((r) => (
                        <button
                          className="st-row"
                          key={r.id}
                          aria-pressed={signal?.id === r.id}
                          onClick={() => seek(r.id)}
                        >
                          <small>+{r.t}s</small>
                          {r.label}
                          <b>
                            {r.ms ? r.ms + ' ms' : r.z ? r.z + 'σ' : 'Change'}
                          </b>
                        </button>
                      ))}
                    {!rows.some((r) => r.name === selected) && (
                      <p>No observation at this point in the replay.</p>
                    )}
                    {featured && (
                      <>
                        <h3>Trace · failed checkout</h3>
                        {rows
                          .filter((r) => r.ms)
                          .map((r) => (
                            <button
                              className="st-row"
                              key={r.id}
                              onClick={() => seek(r.id)}
                            >
                              {r.name}
                              <progress value={r.ms} max="892" />
                              {r.ms} ms
                            </button>
                          ))}
                        <button onClick={() => go('Releases')}>
                          Compare v4.7 and v4.8
                        </button>
                      </>
                    )}
                  </>
                )}
                {side === 'Quality' && (
                  <>
                    <h2>{groups.length} event groups</h2>
                    {initial?.assessment?.metadata && (
                      <Metadata
                        value={initial.assessment.metadata}
                        canInspect={!!member && !member.recovery}
                      />
                    )}
                    <p>
                      Group identical service, metric and deviation within three
                      seconds of the first alert.
                    </p>
                    <button onClick={() => separate(!split)}>
                      {split ? 'Regroup' : 'Split duplicates'}
                    </button>
                    <p>
                      {rows.filter((r) => r.ms).length} spans ·{' '}
                      {
                        nodes.filter((n) => !rows.some((r) => r.name === n))
                          .length
                      }{' '}
                      services without observations ·{' '}
                      {featured
                        ? 'Sample clocks synchronized. Metadata frozen at D12.'
                        : 'Clock skew and ingest delay unknown.'}
                    </p>
                    {featured && (
                      <article>
                        <h3>Collector delay</h3>
                        <p>
                          {delayed
                            ? 'A14 sampled at +7s, received at +17s. Ledger now arrives first. Compare event time before acting.'
                            : 'All events displayed in observation order. Delay A14 by 10 seconds to see why arrival order can mislead.'}
                        </p>
                        <button
                          aria-pressed={delayed}
                          onClick={() => {
                            delay(!delayed)
                            time(end)
                            play(false)
                            test(false)
                            mark(null)
                          }}
                        >
                          {delayed ? 'Restore event time' : 'Delay A14'}
                        </button>
                        <p>
                          {rows.filter((r) => r.ms).length} of 3 expected spans
                          visible ·{' '}
                          {compare
                            ? 'Newer dependency metadata available'
                            : 'Using the original map'}
                        </p>
                      </article>
                    )}
                    {groups.map((g) => (
                      <button
                        className="st-row"
                        key={g[0].id}
                        onClick={() => seek(g[0].id)}
                      >
                        {g[0].name} · {g[0].label}
                        <b>×{g.length}</b>
                      </button>
                    ))}
                  </>
                )}
              </section>
            )}
          </div>
        </div>
        {view === 'Releases' && featured && <Reliability evidence={seek} />}
        {view === 'Case history' && (
          <section>
            <h2>Similar resolved incidents</h2>
            <p>
              {initial
                ? 'Saved vector matches · resolved and unflagged'
                : 'Synthetic history · cosine similarity across shared event labels at the replay clock'}
            </p>
            {matches.map((m) => (
              <article key={m.id}>
                <span className="st-tag">
                  {m.id.slice(0, 12)} / {percent(m.similarity)} match
                </span>
                <h3>{m.cause}</h3>
                {m.resolved_at && (
                  <small>
                    Resolved {new Date(m.resolved_at).toLocaleString()} · same
                    workspace and environment · cosine similarity across seven
                    signal attributes
                  </small>
                )}
                <p>{m.common?.join(' · ')}</p>
                <p>
                  {m.action ||
                    'Review the original case for resolution evidence.'}
                </p>
              </article>
            ))}
            {!matches.length && (
              <p>No resolved matches with the available evidence.</p>
            )}
          </section>
        )}
        <div hidden={view !== 'War room'}>
          <WarRoom
            key={run}
            practice={practice}
            active={view === 'War room'}
            signals={all}
            team={initial?.team}
            member={member}
            refresh={refresh}
            endpoint={endpoint}
            record={(action) => {
              track(action)
              if (
                featured &&
                ['Propose', 'Verify', 'Rollback'].includes(action)
              )
                send({ type: 'run', pass: action === 'Verify' })
            }}
            subject={lead}
          />
        </div>
        {featured && (
          <div hidden={view !== 'Response'}>
            <Response state={response} send={send} go={go} />
          </div>
        )}
        {view === 'AI accuracy' && <Accuracy />}
        {view === 'Showcase' && (
          <Showcase {...{ go, seek, log, start, runs, finish, featured }} />
        )}
        {view === 'Import' && <Loader apply={restart} />}
        <footer>
          <ShieldCheck />
          {practice
            ? 'Local exercise · no live writes'
            : 'Shared activity requires authenticated access'}{' '}
          · {featured ? 'Checkout lab / 01' : 'Studio'}
        </footer>
      </div>
    </main>
  )
}
