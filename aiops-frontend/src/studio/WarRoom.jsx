import { useState } from 'react'
import { advance, transitions } from './model'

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
  const reviewing = current === 'pending'
  const acting = practice ? role : reviewing ? 'Reviewer' : 'Operator'
  const blocked =
    reviewing && !practice && team?.drill?.actor === member?.username
  async function submit(action) {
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
            ? 'RB-07 · ' +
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
    wait(true)
    try {
      const res = await fetch(endpoint + '/activity', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          kind: 'note',
          version: team.version,
          ...(action
            ? { simulation: action.split(' ')[0].toLowerCase() }
            : { note }),
        }),
      })
      if (res.status === 409) {
        review(team.version)
        await refresh()
        return
      }
      if (!res.ok)
        throw Error(
          'Update declined. Check your role and the latest incident version.',
        )
      if (!action) type('')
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
        <span className="st-tag">RB-07 / Release engineering</span>
        <h2>Isolate the candidate</h2>
        <p>
          Sandbox only. Redirect the candidate cohort to the stable control.
          Roll back if errors exceed 1% or p95 exceeds 350 ms. Infrastructure
          stays unchanged.
        </p>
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
        <p>
          Internal · {subject} is under investigation. Simulation status is{' '}
          {current}. Confirm service health before closing.
        </p>
        <p>
          Customer · We are investigating a possible service disruption. We will
          share verified impact and recovery details as they become available.
        </p>
        <small>Review before sharing. No messages are sent.</small>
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
            <textarea
              value={draft}
              onChange={(e) => type(e.target.value)}
              maxLength={850}
              aria-label="Decision text"
              placeholder="Add evidence IDs, a decision or a next check…"
            />
            {conflict !== null && (
              <article>
                <b>
                  Your draft is still above. Compare with version {team.version}
                  .
                </b>
                <p>
                  {events[0]?.actor} · {events[0]?.note}
                </p>
                <button onClick={() => review(null)}>
                  Keep draft and review again
                </button>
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
          </article>
        ))}
      </section>
    </div>
  )
}
