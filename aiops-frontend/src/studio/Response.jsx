import { useState } from 'react'
import { roster, rotation, quota, reviews } from './dispatch'
import { percentile } from './model'

function Review() {
  const [filter, choose] = useState('All'),
    [metric, measure] = useState('restore'),
    [selected, open] = useState('')
  const cases = reviews.filter((r) => filter === 'All' || r.name === filter)
  const subset = cases.filter((r) => Number.isFinite(r[metric]))
  const detail = cases.find((r) => r.id === selected)
  return (
    <section>
      <span className="st-tag">Review / synthetic history</span>
      <h2>Response times</h2>
      <div className="st-flex">
        <select
          aria-label="Service filter"
          value={filter}
          onChange={(e) => choose(e.target.value)}
        >
          {['All', 'Payments', 'Ledger', 'Edge'].map((n) => (
            <option key={n}>{n}</option>
          ))}
        </select>
        <select
          aria-label="Response metric"
          value={metric}
          onChange={(e) => measure(e.target.value)}
        >
          <option value="ack">Acknowledge</option>
          <option value="mitigate">Mitigate</option>
          <option value="restore">Recover</option>
        </select>
      </div>
      <h3>
        p50 {percentile(subset, metric, 0.5)} min · p95{' '}
        {percentile(subset, metric, 0.95)} min
      </h3>
      <p>
        {subset.length} cases · {cases.length - subset.length} missing
        measurements excluded. Nearest rank, minutes after detection.
      </p>
      {cases.map((r) => (
        <button
          className="st-row"
          key={r.id}
          aria-pressed={selected === r.id}
          onClick={() => open(r.id)}
        >
          {r.id} · {r.name}
          {r[metric] !== null && <progress value={r[metric]} max={35} />}
          {r[metric] ?? 'Missing'}
        </button>
      ))}
      {detail && (
        <article>
          {detail.id} · Acknowledged +{detail.ack}m · Mitigated +
          {detail.mitigate}m ·{' '}
          {detail.restore
            ? 'Resolved +' + detail.restore + 'm'
            : 'No resolution recorded'}
        </article>
      )}
    </section>
  )
}

function Readiness() {
  const [used, use] = useState(73),
    [elapsed, tick] = useState(0),
    [keys, update] = useState([
      {
        name: 'Webhook signature',
        owner: 'Ari',
        expires: 30,
        rotated: 0,
        revision: 1,
      },
      {
        name: 'Report publisher',
        owner: 'Kai',
        expires: 14,
        rotated: -16,
        revision: 1,
      },
    ])
  function modify(i, patch) {
    update(keys.map((k, j) => (j === i ? { ...k, ...patch } : k)))
  }
  return (
    <section>
      <span className="st-tag">Operations / training values only</span>
      <h2>Free allowance · {quota(used, 100)}</h2>
      <p>
        {100 - used}% remaining · warning begins at 80% used. This slider never
        changes billing.
      </p>
      <input
        type="range"
        aria-label="Quota used"
        value={used}
        min={0}
        max={100}
        onChange={(e) => use(+e.target.value)}
      />
      <p>
        {used >= 80
          ? 'Use the cached replay or Firebase if Railway is asleep or unavailable.'
          : 'Idle instances can sleep. The next request may be slow.'}
      </p>
      <a href="https://aiops-recovery-012-e5e1a3.web.app/#investigate">
        Firebase library ↗
      </a>
      <h3>Rotation practice · day {elapsed}</h3>
      <button onClick={() => tick(elapsed + 7)}>Advance one week</button>
      {keys.map((k, i) => (
        <article key={k.name}>
          <b>
            {k.name} · v{k.revision}
          </b>
          <p>
            Owner {k.owner} · rotated {elapsed - k.rotated} days ago ·{' '}
            {k.expires > elapsed
              ? k.expires - elapsed + ' days left'
              : 'Expired'}
          </p>
          {!k.old ? (
            <button
              onClick={() =>
                modify(i, {
                  old: k.revision,
                  revision: k.revision + 1,
                  rotated: elapsed,
                  expires: elapsed + 30,
                  verified: false,
                })
              }
            >
              Stage next version
            </button>
          ) : (
            <>
              <p>
                Retiring v{k.old} ·{' '}
                {k.verified ? 'Overlap checked' : 'Awaiting check'}
              </p>
              <button
                disabled={k.verified || k.expires <= elapsed}
                onClick={() => modify(i, { verified: true })}
              >
                Simulate overlap check
              </button>
              <button
                disabled={!k.verified || k.expires <= elapsed}
                onClick={() => modify(i, { old: null })}
              >
                Revoke predecessor
              </button>
              {k.expires <= elapsed && (
                <button
                  onClick={() =>
                    modify(i, {
                      revision: k.revision + 1,
                      rotated: elapsed,
                      expires: elapsed + 30,
                      verified: false,
                    })
                  }
                >
                  Replace expired candidate
                </button>
              )}
            </>
          )}
        </article>
      ))}
      <small>
        Simulated metadata only. No secret values are created, collected or
        changed.
      </small>
    </section>
  )
}
export default function Response({ state: s, send, go }) {
  const [hour, setHour] = useState(8),
    [role, choose] = useState('Commander'),
    [target, to] = useState('Kai')
  const [owner, assign] = useState('Ari'),
    [date, due] = useState(''),
    [task, type] = useState(''),
    [fail, setFail] = useState(true)
  const [primary, backup] = rotation(hour)
  const p = s.page
  return (
    <div className="st-grid">
      <section>
        <span className="st-tag">
          INC-2841 / local simulation / +{s.clock}m
        </span>
        <h2>On-call rehearsal</h2>
        <div className="st-flex">
          <label>
            Start hour UTC{' '}
            <select
              value={hour}
              disabled={!!p && !p.ack}
              onChange={(e) => setHour(+e.target.value)}
            >
              {Array.from({ length: 24 }, (_, i) => (
                <option key={i}>{i}</option>
              ))}
            </select>
          </label>
          <button
            className="st-primary"
            disabled={!!p && !p.ack}
            onClick={() => send({ type: 'page', hour })}
          >
            Page primary
          </button>
          <button onClick={() => send({ type: 'minute' })}>+1 min</button>
          <button disabled={!p || p.ack} onClick={() => send({ type: 'ack' })}>
            Acknowledge
          </button>
        </div>
        <p>
          {primary.name} · {primary.zone} → {backup.name} · {backup.zone} after
          five unanswered minutes
        </p>
        <p role="status">
          {p
            ? p.ack
              ? 'Acknowledged after ' + (p.ackAt - p.at) + 'm'
              : p.escalated
                ? 'Escalated to ' + p.backup.name
                : 'Waiting for ' + p.primary.name
            : 'No active page'}
        </p>
        <h3>Shift handoff</h3>
        {Object.entries(s.roles).map(([r, n]) => (
          <div className="st-line" key={r}>
            {r}
            <b>{n}</b>
          </div>
        ))}
        {s.handoff ? (
          <button onClick={() => send({ type: 'accept' })}>
            Accept {s.handoff.role} as {s.handoff.target}
          </button>
        ) : (
          <div className="st-flex">
            <select
              aria-label="Role"
              value={role}
              onChange={(e) => choose(e.target.value)}
            >
              {Object.keys(s.roles).map((r) => (
                <option key={r}>{r}</option>
              ))}
            </select>
            <select
              aria-label="Next responder"
              value={target}
              onChange={(e) => to(e.target.value)}
            >
              {roster.map((r) => (
                <option key={r.name}>{r.name}</option>
              ))}
            </select>
            <button
              disabled={s.roles[role] === target}
              onClick={() => send({ type: 'handoff', role, target })}
            >
              Request handoff
            </button>
          </div>
        )}
        <h3>Ticket delivery</h3>
        <div className="st-flex">
          <label>
            <input
              type="checkbox"
              checked={fail}
              onChange={(e) => setFail(e.target.checked)}
            />{' '}
            Fail delivery
          </label>
          <button onClick={() => send({ type: 'deliver', fail })}>
            {s.ticket?.delivered
              ? 'Replay delivery'
              : s.ticket
                ? 'Retry delivery'
                : 'Create ticket'}
          </button>
        </div>
        <p>
          {s.ticket
            ? s.ticket.id +
              ' · attempts ' +
              s.ticket.attempts +
              ' · ' +
              (s.ticket.receipt || 'No receipt')
            : 'No ticket yet.'}{' '}
          {s.ticket?.delivered &&
            'Duplicate events reuse the existing receipt.'}
        </p>
        <small>No external messages or tickets are sent.</small>
      </section>
      <section>
        <span className="st-tag">After the incident</span>
        <h2>Follow-up verification</h2>
        <input
          aria-label="Follow-up task"
          value={task}
          maxLength={90}
          onChange={(e) => type(e.target.value)}
          placeholder="Repeat checkout drill"
        />
        <div className="st-flex">
          <select
            value={owner}
            aria-label="Task owner"
            onChange={(e) => assign(e.target.value)}
          >
            {roster.map((r) => (
              <option key={r.name}>{r.name}</option>
            ))}
          </select>
          <input
            aria-label="Target date"
            type="date"
            value={date}
            onChange={(e) => due(e.target.value)}
          />
          <button
            disabled={!date || !task.trim()}
            onClick={() => {
              send({ type: 'task', title: task, due: date, owner })
              type('')
            }}
          >
            Assign task
          </button>
        </div>
        <p>
          Verify a new RB-07 run in the War room after assigning the task. A
          failed or reverted run cannot close it.
        </p>
        <button onClick={() => go('War room')}>Open War room</button>
        {s.tasks.map((t) => (
          <article key={t.id}>
            <b>{t.title}</b>
            <p>
              {t.owner} · {t.due}
            </p>
            {t.proof ? (
              'Closed · RB-07 run ' + t.proof
            ) : (
              <button
                disabled={s.lastPass <= t.after}
                onClick={() => send({ type: 'close', id: t.id })}
              >
                Close with verification
              </button>
            )}
          </article>
        ))}
        <h3>Decision timeline</h3>
        <div className="st-list">
          {s.log.map((l, i) => (
            <div key={i} className="st-line">
              <small>+{l.at}m</small>
              {l.message}
            </div>
          ))}
        </div>
      </section>
      <Review />
      <Readiness />
    </div>
  )
}
