import React, { useEffect, useRef, useState } from 'react'
import { Activity, Network, Layers, Radar, BookOpen, X } from 'lucide-react'
import { Copilot } from './Copilot'
import { api } from '../hooks/useApi'

const stages = [
  [
    Activity,
    'Ingest',
    'Metrics arrive through the API. Kafka provides an additional event path when configured.',
    'Metric samples',
    'Service ID, time and value',
  ],
  [
    Radar,
    'Detect',
    'An exponentially weighted moving average tracks recent behavior. A deviation becomes evidence for investigation.',
    'Metric samples → anomalies',
    'Baseline and deviation',
  ],
  [
    Network,
    'Correlate',
    'Service dependencies and the order of alerts help distinguish a failing service from callers experiencing the delay.',
    'Anomalies + dependency graph',
    'Ranked causes and affected services',
  ],
  [
    Layers,
    'Compare',
    'A seven-value anomaly signature can retrieve similar incidents by cosine similarity. Check false positives before acting.',
    'Incident + historical records',
    'Similar incidents and false positives',
  ],
  [
    BookOpen,
    'Respond',
    'Review evidence, test a counterfactual and inspect the ranked runbooks. The console includes a canary simulation and human approval.',
    'Diagnosis and runbook history',
    'Response plan and post-mortem',
  ],
]
const examples = [
  {
    incident_id: 'inc-default',
    root_cause_service: 'Payment Service',
    root_cause_type: 'db_connection_exhaustion',
    simulated: true,
  },
  {
    incident_id: 'inc-2',
    root_cause_service: 'Product Catalog',
    root_cause_type: 'search_latency',
    simulated: true,
  },
]
function Architecture() {
  const [index, setIndex] = useState(2)
  const [Icon, name, description, input, output] = stages[index]
  return (
    <>
      <div className="pipeline">
        {stages.map(([Glyph, label], i) => (
          <button
            key={label}
            aria-pressed={index === i}
            onClick={() => setIndex(i)}
          >
            <Glyph />
            {label}
          </button>
        ))}
      </div>
      <article key={index}>
        <Icon size={36} />
        <h2>{name}</h2>
        <p>{description}</p>
        <small>INPUT</small>
        <p>{input}</p>
        <small>OUTPUT</small>
        <p>{output}</p>
      </article>
    </>
  )
}
function Memory({ incidents, detail, select }) {
  const [q, search] = useState('')
  const [matches, setMatches] = useState([])
  const [state, status] = useState('')
  const signature = detail?.anomaly_signature
  const eligible = !detail?.simulated && signature?.length === 7
  async function lookup(only) {
    status('Searching…')
    setMatches([])
    try {
      const hits = (await api.findSimilar(signature, only))
        .filter((x) => x.incident_id !== detail.id)
        .slice(0, 5)
      setMatches(hits)
      status(
        hits.length
          ? 'Cosine similarity · ' + (only ? 'false positives' : 'all matches')
          : 'No other matches returned.',
      )
    } catch {
      status(
        'Similarity search unavailable. You can still search loaded incidents.',
      )
    }
  }
  const rows = [...incidents, ...examples].filter((r) =>
    [
      r.id,
      r.incident_id,
      r.root_cause_type,
      r.root_cause_service,
      ...(r.affected_services || []),
    ]
      .join(' ')
      .replaceAll('_', ' ')
      .toLowerCase()
      .includes(q.toLowerCase().replaceAll('_', ' ').trim()),
  )
  return (
    <>
      <input
        autoFocus
        placeholder="Search loaded incidents by service, cause or ID"
        aria-label="Search incidents"
        value={q}
        onChange={(e) => search(e.target.value)}
      />
      <div className="case-list">
        {rows.map((r) => {
          const id = r.id || r.incident_id
          return (
            <button
              key={id}
              onClick={() => select(id)}
              aria-pressed={id === detail?.id}
            >
              <small>{r.simulated ? 'EXAMPLE' : id.slice(0, 8)}</small>
              <b>{r.root_cause_service || 'Unassigned'}</b>
              <span>{r.root_cause_type?.replaceAll('_', ' ')}</span>
            </button>
          )
        })}
        {!rows.length && <p>No matching incidents</p>}
      </div>
      <h3>Similar incidents</h3>
      {eligible ? (
        <div className="tool-row">
          <button
            disabled={state === 'Searching…'}
            onClick={() => lookup(false)}
          >
            Find similar
          </button>
          <button
            disabled={state === 'Searching…'}
            onClick={() => lookup(true)}
          >
            False positives only
          </button>
        </div>
      ) : (
        <p>
          Select a stored incident with a seven-value signature to search by
          similarity.
        </p>
      )}
      <p role="status">{state}</p>
      {matches.map((m) => (
        <p key={m.incident_id}>
          <b>{(m.similarity * 100).toFixed(1)}%</b> ·{' '}
          {m.root_cause_type?.replaceAll('_', ' ')} ·{' '}
          {m.was_false_positive ? 'Flagged false positive' : 'Unflagged'}
          <br />
          <small>{m.incident_id}</small>
        </p>
      ))}
    </>
  )
}
export function InvestigationTools({ incidents, detail, select, commands }) {
  const dialog = useRef(null)
  const [panel, show] = useState('Incident memory')
  function launch(name) {
    show(name)
    if (!dialog.current.open) dialog.current.showModal()
  }
  useEffect(() => {
    function key(e) {
      if (
        (e.ctrlKey || e.metaKey) &&
        e.key.toLowerCase() === 'k' &&
        !document.querySelector('.modal-overlay')
      ) {
        e.preventDefault()
        launch('Quick actions')
      }
    }
    window.addEventListener('keydown', key)
    return () => window.removeEventListener('keydown', key)
  }, [])
  const close = () => dialog.current.close()
  return (
    <>
      <button onClick={()=>launch('Copilot')}>✳ Ask copilot</button>
      <button onClick={() => launch('Incident memory')}>
        Investigate · Ctrl K
      </button>
      <dialog
        className="investigate"
        ref={dialog}
        aria-label="Investigation tools"
        onClick={(e) => {
          if (e.target === dialog.current) close()
        }}
      >
        <div>
          <div className="tool-row">
            {['Copilot', 'Incident memory', 'Architecture', 'Quick actions'].map((p) => (
              <button
                key={p}
                aria-pressed={panel === p}
                onClick={() => show(p)}
              >
                {p}
              </button>
            ))}
            <button aria-label="Close investigation" onClick={close}>
              <X size={17} />
            </button>
          </div>
          {panel === 'Copilot' ? <Copilot key={detail?.id} detail={detail}/> : panel === 'Incident memory' ? (
            <Memory
              key={detail?.id}
              incidents={incidents}
              detail={detail}
              select={(id) => {
                close()
                select(id)
              }}
            />
          ) : panel === 'Architecture' ? (
            <Architecture />
          ) : (
            <div className="case-list">
              {Object.entries(commands).map(([name, action]) => (
                <button
                  key={name}
                  onClick={() => {
                    close()
                    action()
                  }}
                >
                  {name} ↗
                </button>
              ))}
            </div>
          )}
        </div>
      </dialog>
    </>
  )
}
