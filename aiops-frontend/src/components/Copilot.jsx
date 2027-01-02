import { lookupRecord } from '../investigate/model'
import { useState, useRef, useEffect } from 'react'
import { ArrowRight, BrainCircuit, Database, LoaderCircle } from 'lucide-react'
import { API_BASE } from '../hooks/useApi'
import { answer, answers, chapters } from '../preview/model'
import './copilot.css'

const prompts = [
  'Which service triggered first?',
  'What is the likely cause?',
  'Which anomalies were recorded?',
  'What evidence supports this?',
  'What else could explain it?',
  'Was there a deployment?',
  'Any similar incidents?',
  'What should I check next?',
]

export function Copilot({ detail, investigation, preview = false, jump, onObservation, offline = false }) {
  const incident = preview ? 'INC-4821' : detail?.id
  const [status, setStatus] = useState(null)
  const [query, setQuery] = useState('')
  const [result, setResult] = useState(null)
  const [last, setLast] = useState('')
  const [busy, setBusy] = useState(false)
  const [draft, setDraft] = useState(true)
  const [fallback, setFallback] = useState(false)
  const [message, setMessage] = useState('')
  const request = useRef(null)
  useEffect(() => {
    if (offline) {
      setStatus({ configured: false })
      return
    }
    const controller = new AbortController()
    fetch(API_BASE + '/copilot/status', { signal: controller.signal })
      .then((r) => (r.ok ? r.json() : Promise.reject()))
      .then(setStatus)
      .catch(() => {
        if (!controller.signal.aborted) setStatus({ configured: false })
      })
    return () => {
      controller.abort()
      request.current?.abort()
    }
  }, [offline])
  const disabled = !preview && (!incident || detail.simulated)
  const model = !offline && status?.configured && !fallback
  const generating = model && draft && status.generator
  const cloud = model && !['local', 'semantic'].includes(status.provider)

  function lookup(q) {
    if (preview) {
      const row = answer(q)
      return { answer: row[2], local: true, chapter: row[3] }
    }
    return { local: true, answer: lookupRecord(detail, investigation, q) }
  }
  async function submit(text) {
    const q = text.trim()
    if (disabled || busy || q.length < 3) return
    setLast(q)
    setQuery('')
    setMessage('')
    setResult(null)
    if (!model) {
      setResult(lookup(q))
      return
    }
    const controller = new AbortController()
    request.current = controller
    const timer = setTimeout(() => controller.abort(), generating ? 105000 : 48000)
    setBusy(true)
    try {
      const res = await fetch(API_BASE + '/copilot/ask', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        signal: controller.signal,
        body: JSON.stringify({ question: q, incident, generate: !!generating }),
      })
      if (!res.ok)
        throw Error(
          res.status === 429
            ? 'Copilot busy. Retry shortly.'
            : 'Model answer unavailable.',
        )
      const data = await res.json()
      if (data.incident !== incident || !data.answer)
        throw Error('Unexpected incident response.')
      setResult(data)
    } catch (e) {
      setMessage(e.name === 'AbortError' ? 'Request stopped.' : e.message)
      setResult(lookup(q))
    } finally {
      clearTimeout(timer)
      setBusy(false)
    }
  }
  const shown = result || (preview && !model ? lookup(answers[0][0]) : null)
  return (
    <div className="copilot">
      <div className="co-status">
        <BrainCircuit size={18} />
        <span>
          {!status
            ? 'Checking model…'
            : !model
              ? 'Evidence lookup'
              : cloud
                ? status.provider + ' · ' + status.model
                : status.provider === 'semantic'
                  ? generating ? status.generator + ' · AI draft' : 'On-server AI · ' + status.model
                  : 'Local AI · ' + status.model}
        </span>
        {status?.configured && (
          <button
            type="button"
            disabled={busy}
            onClick={() => {
              setFallback(!fallback)
              setMessage('')
              setResult(null)
              setLast('')
            }}
          >
            {model ? 'Use lookup' : 'Use AI'}
          </button>
        )}
      </div>
      {model && status.generator && (
        <div className="co-prompts" aria-label="Answer style">
          {['AI draft', 'Exact evidence'].map((label, i) => (
            <button type="button" disabled={busy} key={label}
              aria-pressed={draft === (i === 0)}
              onClick={() => { setDraft(i === 0); setLast(''); setResult(null); setMessage('') }}>
              {label}
            </button>
          ))}
        </div>
      )}
      <div className="co-context">
        <Database size={14} />
        {preview
          ? 'INC-4821 · simulated replay'
          : disabled
            ? 'Training example'
            : detail.root_cause_service_name + ' · ' + incident.slice(0, 8)}
      </div>
      {disabled ? (
        <p>
          Select a saved incident or run the one-click demo to ask about stored
          evidence. The guided replay has its own copilot.
        </p>
      ) : (
        <>
          {cloud && (
            <p>
              Your question and selected incident facts will go to{' '}
              {status.provider}. Leave out secrets and personal information.
            </p>
          )}
          <div className="co-prompts">
            {(preview ? answers.map((a) => a[0]) : prompts).map((q) => (
              <button
                type="button"
                key={q}
                disabled={busy || !status}
                aria-pressed={last === q}
                onClick={() => submit(q)}
              >
                {q}
              </button>
            ))}
          </div>
          <div className="co-reply" aria-live="polite">
            {last && <strong>{last}</strong>}
            {busy ? (
              <p className="co-busy">
                <LoaderCircle size={17} />
                {generating ? 'Drafting from selected evidence… The model may take a minute to wake.' : 'Reading incident evidence…'}{' '}
                <button onClick={() => request.current?.abort()}>Stop</button>
              </p>
            ) : shown ? (
              <div key={last}>
                <small>
                  {message}{' '}
                  {shown.encoder_unavailable && 'Encoder offline. Using evidence lookup. '}
                  {shown.fallback === 'generator_busy' ? 'Generator busy. ' :
                    shown.fallback === 'exact_required' ? 'Quoting the original record. ' :
                    shown.fallback === 'generator_cooling' ? 'Generator reconnecting. ' :
                    shown.fallback ? 'No verified draft. ' : ''}
                  {shown.local || shown.mode === 'lookup'
                    ? 'Evidence lookup'
                    : shown.mode === 'extractive'
                      ? 'Model-assisted evidence selection'
                      : 'AI draft · verify against sources'}
                </small>
                {shown.claims?.length?shown.claims.map((line,i)=>{
                  const source=shown.sources?.find(s=>s.id===line.source)
                  return <details key={i} className="co-claim">
                    <summary>{line.text} <b>[{line.source}]</b></summary>
                    <div className="co-fact"><b>{source?.title}</b>{source?.observed&&<small> · {source.time_label || "Incident start"} {new Date(source.observed).toLocaleString()}</small>}<p>{source?.text}</p>
                    {onObservation && source?.signals?.length>0 && <div className="co-observations">
                      <small>Linked observations · UTC</small>
                      {source.signals.map((item,n)=><button type="button" key={item.id}
                        onClick={()=>onObservation(item.id)}>#{n+1} · {new Date(item.at).toISOString().slice(11,19)}</button>)}
                    </div>}
                    {preview&&source?.chapter!=null&&<button onClick={()=>jump(source.chapter)}>Show on timeline</button>}</div>
                  </details>
                }):<p>{shown.answer}</p>}
                {shown.next_check&&<div className="co-fact"><b>Next check</b><p>{shown.next_check}</p></div>}
                {shown.alerts?.map(a=><p key={a} role="status" className="co-advisory">{a}</p>)}
                {shown.quality&&<details><summary>Answer quality · {shown.quality.samples} requests</summary>
                 <small>Current worker · last hour, up to 200 requests · {shown.quality.encoder_errors} encoder errors · {shown.quality.fallbacks} generation fallbacks · {shown.quality.abstentions} refusals · {shown.quality.slow} over 5 seconds</small></details>}
                {shown.evidence && <div className="co-fact"><b>Original evidence</b><p>{shown.evidence}</p></div>}
                {shown.local && preview && (
                  <button
                    className="co-jump"
                    onClick={() => jump(shown.chapter)}
                  >
                    Source · {chapters[shown.chapter]} <ArrowRight size={15} />
                  </button>
                )}
                {shown.sources?.length > 0 && (
                  <details>
                    <summary>
                      Review evidence · {shown.sources.length} sources
                    </summary>
                    {shown.sources.map((s) => (
                      <div className="co-fact" key={s.id}>
                        <b>
                          [{s.id}] {s.title}
                        </b>{' '}
                        {shown.selection === s.id && <small>AI pick</small>}
                        <p>{s.text}</p>
                        {preview && (
                          <button
                            className="co-jump"
                            onClick={() => jump(s.chapter)}
                          >
                            Open {chapters[s.chapter]} ↗
                          </button>
                        )}
                      </div>
                    ))}
                  </details>
                )}
              </div>
            ) : (
              <p>
                Ask about the timeline, diagnosis, similar incidents or next
                checks.
              </p>
            )}
          </div>
          <form
            onSubmit={(e) => {
              e.preventDefault()
              submit(query)
            }}
          >
            <input
              value={query}
              minLength={3}
              maxLength={420}
              disabled={busy}
              onChange={(e) => setQuery(e.target.value)}
              aria-label="Ask about incident"
              placeholder={
                preview
                  ? 'Why did checkout slow down?'
                  : 'Ask about this incident…'
              }
            />
            <button
              aria-label="Ask"
              disabled={busy || !status || query.trim().length < 3}
            >
              <ArrowRight size={19} />
            </button>
          </form>
          <small>Read-only · verify recommendations before acting.</small>
        </>
      )}
    </div>
  )
}
