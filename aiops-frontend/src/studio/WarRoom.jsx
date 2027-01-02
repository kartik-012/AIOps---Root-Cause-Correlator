import { useState, useRef, useEffect } from 'react'
import { advance, transitions } from './model'

import { release, drafts } from './runbooks'
const names = {
  propose: 'pending',
  approve: 'approved',
  reject: 'rejected',
  run: 'observed',
  verify: 'verified',
  rollback: 'reverted',
}
const choices = [
  'Decision',
  'Hypothesis',
  'Rejected option',
  'Correction',
  'Handoff',
  'Follow-up',
]
export default function WarRoom({
  team,
  active,
  signals = [],
  member,
  endpoint,
  refresh,
  practice,
  subject,
  record,
}) {
  const [role, as] = useState('Operator'),
    [stage, set] = useState('ready'),
    [local, append] = useState([])
  const [draft, type] = useState(''),
    [kind, choose] = useState(choices[0]),
    [message, say] = useState(''),
    [busy, wait] = useState(false)
  const [failed, fail] = useState(false),
    [conflict, review] = useState(null),
    [owner, assign] = useState(''),
    [due, date] = useState('')
  const writable =
    practice ||
    (team && ['admin', 'operator'].includes(member?.role) && !member.recovery)
  const current = practice ? stage : names[team?.drill?.step] || 'ready'
  const events = practice ? local : team?.events || []
  const updates = drafts(
    subject,
    team?.phase,
    current,
    team?.version ?? events.length,
  )
  const revision = JSON.stringify(updates)
  const reviewing = current === 'pending'
  const acting = practice ? role : reviewing ? 'Reviewer' : 'Operator'
  const blocked =
    reviewing && !practice && team?.drill?.actor === member?.username
  const pending = useRef(null)
  const [signal, selectSignal] = useState(''),
    [sync, stamp] = useState(''),
    [approved, approve] = useState('')
  const book = team?.casebook,
    correction = book?.correction
  const [base, remember] = useState(null)
  const incoming = events.filter((e) => e.version > base?.version)
  const link = useRef(refresh)
  link.current = refresh
  useEffect(() => {
    if (!active || practice || !team || busy || conflict !== null) return
    let closed = false,
      timer
    const tick = async () => {
      if (closed) return
      if (!document.hidden) {
        const ok = await link.current()
        if (closed) return
        stamp(
          ok
            ? 'Updated ' + new Date().toLocaleTimeString()
            : 'Offline · reconnecting',
        )
      }
      timer = setTimeout(tick, 15000)
    }
    timer = setTimeout(tick, 15000)
    return () => {
      closed = true
      clearTimeout(timer)
    }
  }, [active, busy, practice, !!team, conflict])
  async function submit(action, reviewAction, target) {
    if (!writable || busy || conflict !== null) return
    const note =
      kind +
      ' · ' +
      (kind === 'Follow-up' ? owner + ' by ' + due + ' · ' : '') +
      draft.trim()
    const next = action ? advance(current, action, acting, !failed) : current
    if (action && next === current) return
    say('')
    if (practice) {
      if (action) {
        set(next)
        record(action)
      }
      append([
        {
          actor: role,
          note: action
            ? release.id +
              ' v' +
              release.revision +
              ' · ' +
              action +
              ' → ' +
              next +
              (next === 'observed'
                ? failed
                  ? ' · failed check'
                  : ' · passed check'
                : '')
            : note,
          occurred_at: new Date().toISOString(),
        },
        ...local,
      ])
      if (!action) type('')
      return
    }
    const correcting = !action && !reviewAction && kind === 'Correction' && book
    if (correcting && !signal) {
      say('Select the signal that supports the correction.')
      return
    }
    const edit = !action && !reviewAction
    const input = {
      kind: 'note',
      version: edit && base ? base.version : team.version,
      ...(reviewAction
        ? { review: reviewAction, target }
        : action
          ? { simulation: action.split(' ')[0].toLowerCase() }
          : correcting
            ? { note: draft.trim(), review: 'correct', evidence: signal }
            : { note }),
    }
    const key = JSON.stringify(input)
    if (pending.current?.key !== key)
      pending.current = { key, operation: crypto.randomUUID?.() }
    wait(true)
    try {
      const res = await fetch(endpoint + '/activity', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          ...input,
          operation: pending.current.operation,
        }),
      })
      if (res.status === 409) {
        review(input.version)
        await refresh()
        return
      }
      if (!res.ok)
        throw Error(
          'Update declined. Check your role and the latest incident version.',
        )
      pending.current = null
      if (edit) {
        type('')
        remember(null)
        selectSignal('')
      }
      say(
        (await refresh())
          ? 'Saved to shared history.'
          : 'Saved. Refresh to see the latest version.',
      )
    } catch (e) {
      say(
        e instanceof TypeError
          ? 'Connection interrupted. Refresh before retrying.'
          : e.message,
      )
    } finally {
      wait(false)
    }
  }
  return (
    <div className="st-grid">
      <section>
        <span className="st-tag">
          {release.id} v{release.revision} / {release.owner}
        </span>
        <h2>{release.title}</h2>
        <p>{release.scope}. Infrastructure stays unchanged.</p>
        <details id="st-release-instructions">
          <summary>Approved training procedure · {release.id}</summary>
          <p>{release.prerequisite}</p>
          <ol>
            {Object.values(release.steps)
              .slice(0, 5)
              .map((s) => (
                <li key={s}>{s}</li>
              ))}
          </ol>
        </details>
        <p>
          <b>Next check</b> · {release.steps[current]}
        </p>
        <p>{release.rollback}</p>
        {practice ? (
          <div className="st-flex">
            Practice as{' '}
            {['Operator', 'Reviewer'].map((r) => (
              <button key={r} aria-pressed={role === r} onClick={() => as(r)}>
                {r}
              </button>
            ))}
          </div>
        ) : (
          <p>
            {member?.username} ·{' '}
            {writable ? 'Signed-in responder' : 'Read only'} ·{' '}
            {blocked ? 'A second account must review this proposal.' : ''}
          </p>
        )}
        <h3>Dry run · {current}</h3>
        <p>
          {['verified', 'observed'].includes(current)
            ? failed
              ? '2.4% errors · p95 528 ms · Roll back'
              : '0.2% errors · p95 204 ms · Within limits'
            : 'Forecast from control fixture · 0.2% errors · p95 204 ms'}
        </p>
        {practice && current === 'approved' && (
          <label>
            <input
              type="checkbox"
              checked={failed}
              onChange={(e) => fail(e.target.checked)}
            />{' '}
            Simulate a regression
          </label>
        )}
        <div className="st-flex">
          {writable &&
            (practice || team?.drill) &&
            Object.keys(transitions[current]).map((a) => (
              <button
                key={a}
                className="st-primary"
                disabled={
                  blocked ||
                  busy ||
                  conflict !== null ||
                  advance(current, a, acting, !failed) === current
                }
                onClick={() => submit(a)}
              >
                {a}
              </button>
            ))}
        </div>
        {practice && (
          <p>
            {reviewing
              ? 'Switch to Reviewer for a second opinion.'
              : 'Use Operator to propose, run and verify.'}{' '}
            Practice roles share this screen. Notes last until you leave the
            studio.
          </p>
        )}
        {!practice && !team?.drill && (
          <p>This server has no simulation workflow.</p>
        )}
        <h3>Stakeholder drafts</h3>
        <p>Internal · {updates.internal}</p>
        <p>Customer · {updates.external}</p>
        <button onClick={() => approve(revision)}>
          Mark draft reviewed locally
        </button>
        <p>
          {approved === revision
            ? 'Reviewed for this timeline version.'
            : 'Review required.'}{' '}
          No messages are sent.
        </p>
        {book && (
          <>
            <h3>Evidence review</h3>
            {book.graph ? (
              <p>
                Graph captured at {new Date(book.graph.at).toLocaleString()} ·{' '}
                {book.graph.origin}
              </p>
            ) : (
              writable && (
                <button
                  disabled={busy || conflict !== null}
                  onClick={() => submit(null, 'capture')}
                >
                  Capture current map
                </button>
              )
            )}
            {correction && (
              <article>
                <b>
                  Correction v{correction.version} · {correction.status}
                </b>
                <p>{correction.note}</p>
                <small>
                  Signal {correction.signal} · {correction.actor}{' '}
                  {correction.reviewer
                    ? '· reviewed by ' + correction.reviewer
                    : ''}
                </small>
                {writable &&
                  correction.status === 'pending' &&
                  member.username !== correction.actor && (
                    <div className="st-flex">
                      {['accept', 'decline'].map((op) => (
                        <button
                          key={op}
                          disabled={busy || conflict !== null}
                          onClick={() => submit(null, op, correction.version)}
                        >
                          {op} correction
                        </button>
                      ))}
                    </div>
                  )}
              </article>
            )}
            {Object.entries(book.pins || {}).map(([v, p]) => (
              <article key={v}>
                <b>
                  Pinned v{v} · {p.actor}
                </b>
                <p>{p.note}</p>
                <small>Pinned by {p.pinned_by}</small>{' '}
                {writable && (
                  <button
                    disabled={busy || conflict !== null}
                    onClick={() => submit(null, 'unpin', Number(v))}
                  >
                    Unpin
                  </button>
                )}
              </article>
            ))}
          </>
        )}
      </section>
      <section>
        <div className="st-flex">
          <h2>Decision log</h2>
          {!practice && (
            <button
              disabled={busy}
              onClick={async () =>
                say((await refresh()) ? 'Updated' : 'Refresh failed')
              }
            >
              Refresh
            </button>
          )}
        </div>
        {!practice && team && (
          <small>{sync || 'Refreshes every 15 seconds while visible'}</small>
        )}
        {writable && (
          <>
            <select
              value={kind}
              aria-label="Decision type"
              onChange={(e) => choose(e.target.value)}
            >
              {choices.map((c) => (
                <option key={c}>{c}</option>
              ))}
            </select>
            {kind === 'Follow-up' && (
              <div className="st-flex">
                <input
                  aria-label="Task owner"
                  maxLength={45}
                  value={owner}
                  onChange={(e) => assign(e.target.value)}
                  placeholder="Owner"
                />
                <input
                  aria-label="Due date"
                  type="date"
                  value={due}
                  onChange={(e) => date(e.target.value)}
                />
              </div>
            )}
            {kind === 'Correction' && book && (
              <select
                aria-label="Supporting signal"
                value={signal}
                onChange={(e) => selectSignal(e.target.value)}
              >
                <option value="">Choose supporting evidence</option>
                {signals.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.name} · {r.label} +{r.t}s
                  </option>
                ))}
              </select>
            )}
            <textarea
              value={draft}
              onChange={(e) => {
                if (!practice && !base)
                  remember({ version: team.version, note: events[0]?.note })
                type(e.target.value)
                if (!e.target.value) remember(null)
              }}
              maxLength={850}
              aria-label="Decision text"
              placeholder="Add evidence IDs, a decision or a next check…"
            />
            {conflict !== null && (
              <article>
                <b>Compare your draft with the shared history</b>
                <p>
                  Starting point · v{conflict} ·{' '}
                  {base?.note || 'No earlier note'}
                </p>
                <p>Your draft · {draft || 'No text'}</p>
                {(base ? incoming : events.slice(0, 1)).map((e) => (
                  <p key={e.version}>
                    v{e.version} · {e.actor} · {e.note || e.kind}
                  </p>
                ))}
                <button
                  onClick={() => {
                    remember({ version: team.version, note: events[0]?.note })
                    review(null)
                  }}
                >
                  Keep draft and review again
                </button>
                {draft && incoming.length > 0 && kind !== 'Correction' && (
                  <button
                    disabled={
                      draft.length +
                        incoming.map((e) => e.note || e.kind).join(' / ')
                          .length +
                        3 >
                      850
                    }
                    onClick={() => {
                      type(
                        incoming
                          .slice()
                          .reverse()
                          .map((e) => e.note || e.kind)
                          .join(' / ') +
                          ' / ' +
                          draft,
                      )
                      remember({ version: team.version, note: events[0]?.note })
                      review(null)
                    }}
                  >
                    Combine into new note
                  </button>
                )}
              </article>
            )}
            <button
              disabled={
                busy ||
                conflict !== null ||
                !draft.trim() ||
                (kind === 'Follow-up' && (!owner.trim() || !due))
              }
              onClick={() => submit()}
            >
              {practice ? 'Add practice note' : 'Post to shared history'}
            </button>
          </>
        )}
        <p role="status">{message}</p>
        {!events.length && <p>No decisions yet.</p>}
        {events.map((e, i) => (
          <article key={e.version ?? i}>
            <small>
              {e.actor} · {new Date(e.occurred_at).toLocaleTimeString()}{' '}
              {e.version ? '· v' + e.version : ''}
            </small>
            <p>{e.note || e.kind}</p>
            {writable && book && !book.pins?.[e.version] && (
              <button
                disabled={busy || conflict !== null}
                onClick={() => submit(null, 'pin', e.version)}
              >
                Pin v{e.version}
              </button>
            )}
          </article>
        ))}
      </section>
    </div>
  )
}
