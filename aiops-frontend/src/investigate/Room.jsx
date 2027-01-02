import { useEffect, useRef, useState } from 'react'
import {
  Activity,
  ArrowUpRight,
  ArrowLeft,
  ArrowRight,
  BrainCircuit,
  Check,
  ChevronDown,
  CircleAlert,
  CircleHelp,
  Clock3,
  Copy,
  Download,
  Gauge,
  Layers,
  Orbit,
  PanelRight,
  Radio,
  RefreshCw,
  Search,
  Users,
  X,
} from 'lucide-react'
import { AccountButton, useMember } from '../components/Accounts'
import { Copilot } from '../components/Copilot'
import { API_BASE, api } from '../hooks/useApi'
import { createPortal } from 'react-dom'
import { lazy, Suspense } from 'react'
import SignalMap from './SignalMap'
import {
  clock,
  title,
  confidence,
  example,
  signals,
  handoff,
  elapsed,
} from './model'
import './room.css'

const Studio = lazy(() => import('../studio/Studio'))

const nameOf = (d) => d.root_cause_service_name || 'Unknown origin'
const address = (id) => '#investigate/' + id
const endpoint = (id) => API_BASE + '/investigations/' + encodeURIComponent(id)

function Team({ data, refresh, member }) {
  const team = data.team
  const [message, say] = useState('')
  const [note, write] = useState('')
  const [owner, choose] = useState('')
  const [busy, wait] = useState(false)
  const [conflict, blocked] = useState(false)
  if (!team)
    return (
      <p>
        Team handoffs require a saved incident in the signed-in PostgreSQL
        workspace.
      </p>
    )
  const canWrite = member && member.role !== 'viewer' && !member.recovery
  const resolution = team.casebook?.resolution
  const controls =
    member?.role === 'admin' || !team.owner || member?.username === team.owner
  async function submit(kind) {
    const review = ['confirm_fix','dispute_fix'].includes(kind)
    wait(true)
    say('')
    try {
      const res = await fetch(endpoint(data.incident.id) + '/activity', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          kind: review ? 'note' : kind,
          ...(review ? {review:kind,target:resolution.version} : {}),
          note,
          version: team.version,
          owner: review ? null : owner || null,
        }),
      })
      const value = await res.json()
      if (!res.ok) {
        if (res.status === 409) {
          blocked(true)
          await refresh()
        }
        throw Error(
          typeof value.detail === 'string'
            ? value.detail
            : 'Update rejected. Check the note and your access.',
        )
      }
      write('')
      choose('')
      say('Update recorded.')
      await refresh()
    } catch (e) {
      say(e.message)
    } finally {
      wait(false)
    }
  }
  const action = (kind, label) => (
    <button
      key={kind}
      disabled={
        busy ||
        conflict ||
        (kind !== 'claim' && !note.trim()) ||
        (kind === 'assign' && !owner)
      }
      onClick={() => submit(kind)}
    >
      {label}
    </button>
  )
  return (
    <>
      <div className="im-between">
        <b>{team.owner || 'Unassigned'}</b>
        <span>
          {team.phase} · v{team.version}
        </span>
      </div>
      {resolution && team.phase === 'resolved' && <p>
        Resolution v{resolution.version} · {resolution.status === 'pending' ?
          (resolution.actor === member?.username ? 'Waiting for a different responder to review.' :
            canWrite ? 'Describe how you checked recovery below. Use up to 850 characters.' : 'Awaiting review.')
          : resolution.status + ' by ' + resolution.reviewer + ' · ' + resolution.note}
      </p>}
      {canWrite && (
        <>
          <textarea
            maxLength={1000}
            value={note}
            onChange={(e) => write(e.target.value)}
            aria-label="Handoff note"
            placeholder="What changed, and what should the next person check?"
          />
          <div className="im-actions">
            {action('note', 'Add note')}
            {team.phase === 'resolved' && resolution?.status === 'pending' && member.username !== resolution.actor &&
              <>{action('confirm_fix','Confirm recovery')}{action('dispute_fix','Dispute recovery')}</>}
            {controls && team.phase !== 'resolved' && (
              <>
                {!team.owner && action('claim', 'Take ownership')}
                {team.phase === 'investigating' &&
                  action('monitor', 'Start monitoring')}
                {team.phase === 'monitoring' &&
                  action('resolve', 'Mark resolved')}
              </>
            )}
            {controls &&
              team.phase === 'resolved' &&
              action('reopen', 'Reopen')}
          </div>
          {controls &&
            team.phase !== 'resolved' &&
            team.members.some(
              (x) => x !== team.owner && x !== member.username,
            ) && (
              <div className="im-actions">
                <select
                  value={owner}
                  aria-label="Next owner"
                  onChange={(e) => choose(e.target.value)}
                >
                  <option value="">Next owner</option>
                  {team.members
                    .filter((x) => x !== team.owner && x !== member.username)
                    .map((x) => (
                      <option key={x}>{x}</option>
                    ))}
                </select>
                {action('assign', 'Hand off')}
              </div>
            )}
          <small>
            Changes to incident status require a note. No infrastructure action
            is executed.
          </small>
        </>
      )}
      <p role="status">{message}</p>
      {conflict && (
        <button
          onClick={async () => {
            if (await refresh()) {
              blocked(false)
              say('Review the latest entry before submitting.')
            }
          }}
        >
          Refresh and review
        </button>
      )}
      <h3>Activity</h3>
      {team.events.length === 0 && <p>No team updates yet.</p>}
      {team.events.map((e) => (
        <article key={e.version}>
          <b>
            {e.actor} · {e.kind}
          </b>
          <p>{e.note}</p>
          <small>
            {new Date(e.occurred_at).toLocaleString()} · {e.phase} ·{' '}
            {e.owner_name || 'Unassigned'}
          </small>
        </article>
      ))}
    </>
  )
}

function Review({ data, select }) {
  const a = data.assessment
  const [verified, filter] = useState(true)
  const results = (data.resolved_matches || []).filter(item => !verified || item.outcome === 'confirmed')
  return (
    <>
      {a.checks.map((item) => {
        const Icon = {
          support: Check,
          context: Clock3,
          missing: CircleHelp,
          conflict: CircleAlert,
        }[item.state]
        return (
          <div key={item.label} className={'im-check ' + item.state}>
            <Icon />
            <div>
              <strong>{item.label}</strong>
              <small>{item.state}</small>
              <p>{item.text}</p>
            </div>
          </div>
        )
      })}
      <div className="im-alt">
        <small>COMPETING HYPOTHESIS</small>
        <h3>{a.alternative}</h3>
        <p>{a.test}</p>
      </div>
      {!!data.resolved_matches?.length && <>
        <h3>Recovery checks</h3>
        <label><input type="checkbox" checked={verified} onChange={e => filter(e.target.checked)} /> Show only peer-confirmed outcomes</label>
        <p>Closest resolved cases from the same environment. A second responder’s check cannot prove causation.</p>
        {!results.length && <p>None of the closest matches has a confirmed outcome.</p>}
        {results.map(item => <button key={item.id} className="im-result" onClick={() => select(item.id)}>
          <span>{title(item.cause)} · {item.outcome || 'Unverified'}
            <small>{item.action || 'No recorded action'}</small>
            {item.check && <small>Check · {item.check}</small>}
          </span><b>{confidence(item.similarity)}</b><ArrowUpRight />
        </button>)}
      </>}
      <h3>Prior matches</h3>
      {data.previous.map((p) => (
        <button className="im-result" key={p.id} onClick={() => select(p.id)}>
          <span>
            {title(p.cause)}
            <small>
              {p.id.slice(0, 8)} ·{' '}
              {p.flagged
                ? 'Flagged false positive'
                : p.resolved
                  ? 'Resolved'
                  : 'Open'}
            </small>
          </span>
          <b>{confidence(p.similarity)}</b>
          <ArrowUpRight />
        </button>
      ))}
      {!data.previous.length && <p>No earlier matches retrieved.</p>}
      <small>
        Cosine similarity compares alert signatures. It cannot establish the
        cause.
      </small>
    </>
  )
}

function ExerciseNotes({ data, update }) {
  const [message, report] = useState('')
  const key = 'aiops-drill-' + data.incident.id
  return <div className="dr-notes">
    <label>Practice handoff
      <textarea maxLength={1000} value={data.team.events[0]?.note || ''} onChange={e=>{
        const note=e.target.value
        const events=note?[{actor:'Local',kind:'note',note,occurred_at:new Date().toISOString()}]:[]
        update({...data,team:{...data.team,events}})
        try {
          if(note) sessionStorage.setItem(key,JSON.stringify(events))
          else sessionStorage.removeItem(key)
          report(note?'Saved in this tab only.':'Cleared.')
        } catch {report('Export to keep this note. Browser storage is unavailable.')}
      }} placeholder="Use sample data only. Include observations and the next check."/>
    </label>
    <p role="status">{message || 'Practice notes stay in this tab and are included in the handoff export.'}</p>
  </div>
}

function Investigation({ id, select, still, member, library, actions }) {
  const [data, set] = useState(null)
  const [error, fail] = useState('')
  const [tab, open] = useState('Evidence')
  const [current, pick] = useState('')
  const [notice, say] = useState('')
  const [studio, showStudio] = useState(false)
  const revision = useRef(0)
  const player = useRef(null)
  async function refresh() {
    const n = ++revision.current
    try {
      if (id === 'example') {
        set(example)
        return true
      }
      if (library) {
        const fixture = library.find(x => x.incident.id === id)
        if (!fixture) throw Error('Choose an exercise from the incident library.')
        let events = []
        try {
          const saved = JSON.parse(sessionStorage.getItem('aiops-drill-' + id))
          if (Array.isArray(saved) && typeof saved[0]?.note === 'string')
            events = [{kind:'note',actor:'Local',note:saved[0].note.slice(0,1000),occurred_at:String(saved[0].occurred_at)}]
        } catch { /* Storage may be disabled. */ }
        set({...fixture,team:{phase:'practice',events}})
        fail('')
        return true
      }
      const r = await fetch(endpoint(id), { cache: 'no-store' })
      if (!r.ok)
        throw Error(
          r.status === 404
            ? 'This incident could not be found.'
            : 'The saved record is unavailable.',
        )
      const value = await r.json()
      if (n !== revision.current) return false
      if (value.incident.id !== id) throw Error('Mismatched incident ID')
      set(value)
      fail('')
      return true
    } catch (e) {
      if (n === revision.current) fail(e.message)
      return false
    }
  }
  useEffect(() => {
    refresh()
    return () => {
      revision.current++
    }
  }, [id])
  useEffect(() => {
    if (!data || studio) return
    actions.current = (target) => {
      if (target === 'Studio') return showStudio(true)
      open(target)
      requestAnimationFrame(() => {
        const button = document.querySelector('#room-tools .im-tabs [aria-pressed="true"]')
        button?.focus()
        button?.scrollIntoView({block:'start'})
      })
    }
    return () => { actions.current = null }
  }, [data, studio, actions])
  if (!data)
    return (
      <div className="im-empty">
        {error || 'Loading evidence…'}{' '}
        {error && <button onClick={refresh}>Retry</button>}
      </div>
    )
  const d = data.incident
  const rows = signals(d)
  if (studio) return createPortal(<Suspense fallback={<p>Opening Studio…</p>}>
    <Studio initial={data} still={still} member={member} sample={!!library || id === 'example'}
      refresh={refresh} endpoint={endpoint(id)} exit={() => showStudio(false)}/>
  </Suspense>, document.body)
  const selected = rows.find((x) => x.id === current) || rows[0]
  const services = new Set(d.affected_services.map((s) => s.service_id))
  if (d.root_cause_service_id) services.add(d.root_cause_service_id)
  const gap = rows.length > 1 ? elapsed(rows.at(-1).offset) : '—'
  function save() {
    const a = document.createElement('a')
    a.href = URL.createObjectURL(
      new Blob([handoff(data)], { type: 'text/plain;charset=utf-8' }),
    )
    a.download = 'handoff-' + id.slice(0, 8) + '.txt'
    a.click()
    setTimeout(() => URL.revokeObjectURL(a.href), 5000)
  }
  return (
    <>
      <div className="im-head">
        <div>
          <div className="im-meta">
            <i />
            {d.simulated
              ? 'SIMULATED WALKTHROUGH'
              : 'INCIDENT / ' + d.id.slice(0, 8)}{' '}
            <span>
              {data.environment?.toLowerCase() === 'interview'
                ? 'Interview drill'
                : data.environment}{' '}
              · {data.team?.phase || (d.timestamp_end ? 'resolved' : 'open')}
            </span>
          </div>
          <h1>{nameOf(d)}</h1>
          <p>
            {title(d.root_cause_type)} ·{' '}
            {d.simulated
              ? 'Example data'
              : d.timestamp_start.slice(0, 10) +
                ' · ' +
                clock(d.timestamp_start) +
                ' UTC'}
          </p>
        </div>
        <div className="im-actions">
          <button onClick={()=>showStudio(true)}>Incident Studio</button>
          <button
            title="Refresh evidence"
            aria-label="Refresh evidence"
            onClick={async () =>
              say((await refresh()) ? 'Refreshed' : 'Refresh failed')
            }
          >
            <RefreshCw />
          </button>
          <button
            onClick={async () => {
              try {
                await navigator.clipboard.writeText(
                  location.href.split('#')[0] + address(id),
                )
                say('Link copied')
              } catch {
                say('Copy the address from your browser.')
              }
            }}
          >
            <Copy /> Link
          </button>
          <button onClick={save}>
            <Download /> Handoff
          </button>
          <button
            className="im-primary"
            onClick={() => {
              open('Copilot')
              document
                .getElementById('room-tools')
                ?.scrollIntoView({ block: 'nearest' })
            }}
          >
            <BrainCircuit /> Ask copilot
          </button>
        </div>
      </div>
      <div className="im-status" role="status">
        {error || notice}
      </div>
      <div className="im-columns">
        <div>
          <div className="im-board">
            <div className="im-stats">
              {[
                [Gauge, 'Confidence', confidence(d.confidence_at_detection)],
                [Layers, 'Services', services.size],
                [Activity, 'Anomalies', rows.length],
                [Clock3, 'Alert gap', gap],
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
            <SignalMap
              player={player}
              data={data}
              rows={rows}
              selected={selected}
              pick={pick}
              still={still}
            />
          </div>
          <div className="im-board im-timeline">
            <div className="im-between">
              <h2>Signal timeline</h2>
              <small>UTC · z-score</small>
            </div>
            {rows.map((s) => (
              <button
                key={s.id}
                data-observation={s.id}
                aria-pressed={selected?.id === s.id}
                onClick={() => player.current?.(s)}
              >
                <time>{clock(s.detected_at)}</time>
                <i className={s.severity} />
                <b>{s.name}</b>
                <span>{title(s.metric_type)}</span>
                <em>
                  <u
                    style={{
                      width: Math.min(Math.abs(s.z_score) * 15, 100) + '%',
                    }}
                  />
                </em>
                <code>{s.z_score.toFixed(2)}</code>
              </button>
            ))}
            {selected && (
              <p key={selected.id}>
                {elapsed(selected.offset)} · {selected.severity} ·{' '}
                {title(selected.metric_type)} on {selected.name}
              </p>
            )}
          </div>
        </div>
        <div className="im-board im-detail" id="room-tools">
          <div className="im-tabs">
            {[
              ['Evidence', Radio],
              ['Copilot', BrainCircuit],
              ['Team', Users],
            ].map(([t, Icon]) => (
              <button key={t} aria-pressed={tab === t} onClick={() => open(t)}>
                <Icon />
                {t}
              </button>
            ))}
          </div>
          <section hidden={tab !== 'Evidence'}>
            <Review data={data} select={select} />
          </section>
          <section hidden={tab !== 'Copilot'}>
            {!d.simulated ? (
              <Copilot offline={!!library} detail={d} investigation={data}
                 onObservation={(id)=>{
                   const observation=rows.find(s=>String(s.id)===String(id))
                   if(!observation) return
                   pick(observation.id)
                   player.current?.(observation)
                   const target=document.querySelector('[data-observation="'+CSS.escape(String(id))+'"]')
                   target?.focus({preventScroll:true})
                   target?.scrollIntoView({block:'center',behavior:still?'instant':'smooth'})
                 }} />
            ) : (
              <Copilot
                offline={!!library} preview
                jump={(chapter) => {
                  location.hash = '#preview/' + chapter
                }}
              />
            )}
          </section>
          <section hidden={tab !== 'Team'}>
            {library && data.team ? <ExerciseNotes data={data} update={set}/> : <Team data={data} member={member} refresh={refresh} />}
          </section>
        </div>
      </div>
      <footer>
        <span>
          {(library || d.simulated)
            ? 'Training data'
            : 'Source · stored incident and current service graph'}
        </span>
        {!library && !member?.recovery && <a href={d.simulated ? '#console' : '#console/' + d.id}>
          Open full console <ArrowRight />
        </a>}
      </footer>
    </>
  )
}

export default function Room({ still, toggle, library }) {
  const member = useMember()
  const [records, load] = useState([])
  const [problem, report] = useState('')
  const [loaded, ready] = useState(false)
  const [query, search] = useState('')
  const dialog = useRef(null)
  const actions = useRef(null)
  const storageKey = 'aiops:views:' + JSON.stringify([member?.username, member?.role, !!library, !!member?.recovery])
  const [views, setViews] = useState(() => {
    try {
      const values = JSON.parse(sessionStorage.getItem(storageKey))
      if (Array.isArray(values)) return [...new Set(values.filter(v => typeof v === 'string' && v.length <= 96))].slice(0,8)
    } catch { /* Session storage may be disabled. */ }
    return []
  })
  function updateViews(next) {
    setViews(next)
    try { sessionStorage.setItem(storageKey, JSON.stringify(next)) } catch { /* In-memory only. */ }
  }
  function showLibrary() {
    dialog.current.showModal()
    dialog.current.querySelector('input').focus()
  }
  useEffect(() => {
    function shortcut(e) {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k' &&
          actions.current && !document.querySelector('dialog[open], .modal-overlay')) {
        e.preventDefault()
        showLibrary()
      }
    }
    window.addEventListener('keydown', shortcut)
    return () => window.removeEventListener('keydown', shortcut)
  }, [])
  const [route, change] = useState(location.hash)
  useEffect(() => {
    function changed() {
      change(location.hash)
    }
    window.addEventListener('hashchange', changed)
    if (library) {
      load(library.map(({incident:d}) => ({incident_id:d.id, root_cause_service:d.root_cause_service_name,
        root_cause_type:d.root_cause_type, timestamp_start:d.timestamp_start, confidence:d.confidence_at_detection})))
      ready(true)
      return () => window.removeEventListener('hashchange', changed)
    }
    api
      .getIncidents({ limit: 500 })
      .then((list) => load(list.filter((x) => !x.simulated)))
      .catch(() => report('Incident list unavailable.'))
      .finally(() => ready(true))
    return () => window.removeEventListener('hashchange', changed)
  }, [library])
  const current =
    route.split('/')[1] ||
    records[0]?.incident_id ||
    (loaded && !problem ? 'example' : null)
  function select(id) {
    dialog.current?.close()
    search('')
    location.hash = address(id)
  }
  const filtered = records.filter((r) =>
    [r.root_cause_service, title(r.root_cause_type), r.incident_id]
      .join(' ')
      .toLowerCase()
      .includes(query.trim().toLowerCase()),
  )
  return (
    <div className={'im-room' + (still ? ' im-still' : '')}>
      <header>
        <a href={member?.recovery ? "#investigate" : "#preview"}>
          <Orbit /> AIOps
        </a>
        <span>/</span>
        <b>Investigation</b>
        <div className="im-actions">
          <button onClick={showLibrary}>
            <Search /> Incidents <kbd>Ctrl K</kbd> <ChevronDown />
          </button>
          <button
            onClick={() => toggle(!still)}
            aria-label={still ? 'Enable motion' : 'Reduce motion'}
            title={still ? 'Enable motion' : 'Reduce motion'}
          >
            <Activity />
          </button>
          <AccountButton />
        </div>
      </header>
      <div className="im-frame">
        <div className="im-between im-nav">
          {member?.recovery ? <span>Investigation archive</span> : <a href="#preview">
            <ArrowLeft /> AI preview
          </a>}
          <button onClick={showLibrary}>
            {records.length} {library ? "exercises" : "recent"} · switch incident <ChevronDown />
          </button>
          {!library && !member?.recovery && <a href="#console">
            <PanelRight /> Console
          </a>}
        </div>
        {problem && (
          <p>
            {problem}{' '}
            <button onClick={() => select('example')}>Open example</button>
          </p>
        )}
        {current && (
          <Investigation
            key={current}
            actions={actions}
            id={current}
            still={still}
            member={member}
            library={library}
            select={select}
          />
        )}
      </div>
      <dialog
        ref={dialog}
        aria-label="Choose incident"
        onKeyDown={e => {
          if (!['ArrowUp','ArrowDown'].includes(e.key)) return
          const choices = [...e.currentTarget.querySelectorAll('input, button[data-choice]')]
          const index = choices.indexOf(e.target)
          if (index < 0) return
          e.preventDefault()
          choices[(index + (e.key === 'ArrowDown' ? 1 : -1) + choices.length) % choices.length]?.focus()
        }}
        onClose={() => search('')}
      >
        <div className="im-between">
          <h2>Incident library</h2>
          <button
            aria-label="Close library"
            onClick={() => dialog.current.close()}
          >
            <X />
          </button>
        </div>
        <input
          type="search"
          value={query}
          onChange={(e) => search(e.target.value)}
          maxLength={96}
          onKeyDown={e => {
            if (e.key === 'Enter' && filtered.length && !e.nativeEvent.isComposing) select(filtered[0].incident_id)
          }}
          placeholder="Service, cause, ID or action"
          aria-label="Search incident library"
        />
        <div className="im-commands">
          {query.trim() && !views.includes(query.trim()) &&
            <button onClick={() => updateViews([query.trim(), ...views].slice(0,8))}>Save search in this tab</button>}
          {views.map(v => <span key={v}>
            <button onClick={() => search(v)}>{v}</button>
            <button aria-label={'Forget search ' + v} onClick={() => updateViews(views.filter(x => x !== v))}>×</button>
          </span>)}
        </div>
        <div className="im-commands" aria-label="Case shortcuts">
          {['Evidence','Copilot','Team','Studio', ...(member && !member.recovery && member.role !== 'viewer' && !library && current !== 'example' ? ['Write handoff'] : [])]
            .filter(v => v.toLowerCase().includes(query.trim().toLowerCase()))
            .map(v => <button data-choice key={v} onClick={() => {
              const write = v === 'Write handoff'
              if (!actions.current) return
              dialog.current.close()
              actions.current(write ? 'Team' : v)
              if (write) requestAnimationFrame(() => document.querySelector('#room-tools textarea[aria-label="Handoff note"]')?.focus())
            }}>{v}</button>)}
        </div>
        <small role="status">
          {filtered.length} matches in the latest {records.length} records
        </small>
        {!filtered.length && (
          <p className="im-library-empty">
            {records.length
              ? 'Try another service name or incident ID.'
              : 'Use the console to run a drill, or explore the example below.'}
          </p>
        )}
        {filtered.map((r) => (
          <button
            className="im-result"
            key={r.incident_id}
            data-choice
            onClick={() => select(r.incident_id)}
            aria-pressed={r.incident_id === current}
          >
            <span>
              {r.root_cause_service} · {title(r.root_cause_type)}
              <small>
                {r.timestamp_start?.slice(0, 10)} · {clock(r.timestamp_start)}{' '}
                UTC · {r.incident_id.slice(0, 8)}
              </small>
            </span>
            <b>{confidence(r.confidence)}</b>
            <ArrowRight />
          </button>
        ))}
        <button className="im-result" onClick={() => select('example')}>
          Payment cascade · simulated example <ArrowRight />
        </button>
      </dialog>
    </div>
  )
}
