import { useState } from 'react'

export default function Metadata({ value, canInspect }) {
  const [samples, setSamples] = useState([])
  const [status, setStatus] = useState('')
  async function inspect() {
    setStatus('Checking…')
    try {
      const res = await fetch('/api/v1/kafka/status', {
        cache: 'no-store',
        signal: AbortSignal.timeout(12000),
      })
      if (!res.ok) throw Error()
      const { history, producer_connected } = await res.json()
      setStatus(
        (producer_connected ? 'Connected' : 'Producer unavailable') +
          ' · ' +
          (history
            ? 'Journal check at ' + new Date().toLocaleTimeString()
            : 'Journal not enabled'),
      )
      setSamples((p) => (history ? [history, ...p].slice(0, 8) : []))
    } catch {
      setStatus('Status unavailable. Any earlier samples are retained below.')
    }
  }
  const h = samples[0]
  return (
    <article>
      <b>Current dependency metadata</b>
      <p>
        {value.total} routes · {value.unknown} without a timestamp ·{' '}
        {value.stale} older than 24 hours · {value.future} over 5 minutes ahead
      </p>
      <small>Checked {new Date(value.checked_at).toLocaleString()}</small>
      {canInspect && (
        <>
          <h3>Kafka delivery</h3>
          <button disabled={status === 'Checking…'} onClick={inspect}>
            Check queue
          </button>
          <p role="status">{status}</p>
          {h && (
            <>
              <p>
                {h.retained} of {h.record_limit} records ·{' '}
                {Math.ceil(h.used_bytes / 1024)} KiB retained ·{' '}
                {h.pressure ? 'Capacity warning' : 'Below 80% capacity'}
              </p>
              <p>
                {h.pending} unpublished · {h.awaiting_consumer} awaiting
                processing · oldest {h.oldest_seconds}s
              </p>
              <p>
                {h.restored} restored · {h.telemetry_skipped + h.audit_skipped}{' '}
                duplicates skipped · {h.dead_letters} dead letters{' '}
                {h.latest_dead_letter
                  ? '· latest #' + h.latest_dead_letter
                  : ''}
              </p>
              <small>Awaiting processing · newest first</small>
              {samples.map((sample, i) => (
                <div key={i}>
                  <meter
                    min={0}
                    max={Math.max(
                      1,
                      ...samples.map((s) => s.awaiting_consumer),
                    )}
                    value={sample.awaiting_consumer}
                  />{' '}
                  {sample.awaiting_consumer}
                </div>
              ))}
            </>
          )}
        </>
      )}
    </article>
  )
}
