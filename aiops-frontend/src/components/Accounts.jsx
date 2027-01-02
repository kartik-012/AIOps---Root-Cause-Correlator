import { QRCodeSVG } from 'qrcode.react'
import { createPortal } from 'react-dom'
import { createContext, useContext, useEffect, useRef, useState } from 'react'
import {
  ArrowRight,
  CircleUserRound,
  LogOut,
  Orbit,
  ShieldCheck,
  X,
} from 'lucide-react'
import { API_BASE } from '../hooks/useApi'
import './accounts.css'
import { primary, isWriter, destination, health } from './continuity'

const Identity = createContext(null)
export function useMember() {
  return useContext(Identity)?.user
}

const descriptions = {
  viewer: 'Read incidents, ask the copilot and compare evidence.',
  operator:
    'Investigate, ingest alerts, run correlation and propose responses.',
  admin: 'Manage access, run drills and approve remediation.',
}

async function auth(path, method = 'GET', values) {
  const r = await fetch(API_BASE + '/auth/' + path, {
    method,
    ...(path === 'session' && isWriter(location.origin) ? { signal: AbortSignal.timeout(12000) } : {}),
    cache: 'no-store',
    credentials: 'same-origin',
    headers: values ? { 'Content-Type': 'application/json' } : {},
    body: values && JSON.stringify(values),
  })
  if (!r.headers.get('content-type')?.includes('application/json'))
    throw Error('Service unavailable')
  const data = await r.json()
  if (!r.ok)
    throw Error(
      r.status === 429
        ? 'Please wait a minute before trying again.'
        : data.detail || 'Request failed',
    )
  return data
}

function Constellation() {
  return (
    <svg
      viewBox="-190 -190 380 380"
      aria-hidden="true"
      className="account-orbit"
    >
      <defs>
        <radialGradient id="nucleus">
          <stop stopColor="#f4ffce" />
          <stop offset=".35" stopColor="#b3ee82" />
          <stop offset="1" stopColor="#336b5b" />
        </radialGradient>
      </defs>
      {[0, 1, 2, 3, 4, 5].map((i) => (
        <g key={i} transform={'rotate(' + (i * 30 + 15) + ')'}>
          <ellipse
            rx="160"
            ry={41 + i * 6}
            fill="none"
            stroke="#81d8c8"
            strokeOpacity=".38"
          />
          <circle r={i % 2 ? 5 : 3} fill={i % 2 ? '#cbfc91' : '#9cf9ea'}>
            <animateMotion
              dur={8 + i * 2 + 's'}
              repeatCount="indefinite"
              path={`M160 0 A160 ${41 + i * 6} 0 1 1 -160 0 A160 ${41 + i * 6} 0 1 1 160 0`}
            />
          </circle>
        </g>
      ))}
      <circle r="22" fill="url(#nucleus)" />
    </svg>
  )
}

function Login({ done, mode = 'password', recovery, backup }) {
  const [challenge, ask] = useState(false)
  async function organization(manual = false) {
    wait(true)
    fail('')
    try {
      const { url } = await auth(manual === true ? 'oidc/start?provider=backup' : 'oidc/start', 'POST', {})
      location.assign(url)
    } catch (err) {
      fail(err.message)
      wait(false)
    }
  }
  const [visible, reveal] = useState(false)
  const [error, fail] = useState(
    new URLSearchParams(location.search).get('sso') === 'failed'
      ? 'Organization sign-in failed. Verify your MFA and workspace access.'
      : '',
  )
  const [busy, wait] = useState(false)
  async function signIn(e) {
    e.preventDefault()
    const values = Object.fromEntries(new FormData(e.currentTarget))
    wait(true)
    fail('')
    try {
      if (mode === 'sso') return await organization()
      const result = await auth('login', 'POST', {
        ...values,
        username: values.username.trim().toLowerCase(),
      })
      if (result.challenge) {
        ask(true)
        reveal(false)
      } else done(result)
    } catch (err) {
      fail(err.message)
    } finally {
      wait(false)
    }
  }
  return (
    <div role="main" className="account-entry">
      <section className="account-grid">
        <div className="account-art">
          <strong>
            <Orbit size={23} /> AIOps
          </strong>
          <Constellation />
          <div>
            <small>ROOT CAUSE CORRELATOR</small>
            <h2>Incident operations</h2>
          </div>
        </div>
        <form className="account-form" onSubmit={signIn}>
          <ShieldCheck size={30} color="#c2ef95" />
          <h1>Sign in</h1>
          <p>{recovery ? 'Read-only recovery workspace · Sign in with your viewer identity.' : 'Use your workspace account to investigate incidents.'}</p>
          {mode !== 'password' && (
            <button
              type="button"
              className="account-primary"
              disabled={busy}
              onClick={organization}
            >
              Sign in with your organization <ArrowRight size={17} />
            </button>
          )}
          {mode === 'hybrid' && <small>Or use your workspace password</small>}
          {backup && (
            <button type="button" disabled={busy} onClick={() => organization(true)}>
              Backup sign-in · West authenticator
            </button>
          )}
          {mode !== 'sso' && (
            <>
              <label>
                Username
                <input
                  autoComplete="username"
                  required
                  name="username"
                  maxLength={48}
                  placeholder="Your username"
                />
              </label>
              <label>
                Password
                <input
                  autoComplete="current-password"
                  type={visible ? 'text' : 'password'}
                  name="password"
                  required
                  maxLength={128}
                  placeholder="Your password"
                />
              </label>
              <button
                type="button"
                style={{
                  justifySelf: 'end',
                  color: '#c2ef95',
                  fontSize: 13,
                  background: 'none',
                  border: 0,
                }}
                onClick={() => reveal(!visible)}
              >
                {visible ? 'Hide password' : 'Show password'}
              </button>
              {challenge && (
                <label>
                  Authenticator or recovery code
                  <input
                    autoFocus
                    autoComplete="one-time-code"
                    name="code"
                    required
                    maxLength={48}
                    placeholder="Enter a fresh code"
                  />
                </label>
              )}
              <button disabled={busy} className="account-primary">
                {busy
                  ? 'Signing in…'
                  : challenge
                    ? 'Verify and sign in'
                    : 'Open workspace'}{' '}
                <ArrowRight size={18} />
              </button>
            </>
          )}
          {error && <span role="alert">{error}</span>}
          <small>
            {location.hostname === '127.0.0.1' && location.port === '8001'
              ? 'First local sign-in? Use the username and password in .aiops-local/interview-admin.txt.'
              : 'Need access? Contact your workspace administrator.'}
          </small>
        </form>
      </section>
    </div>
  )
}

function WorkspaceStatus({error, last, attempts}) {
  const [elapsed,setElapsed]=useState(0)
  useEffect(()=>{
    const start=Date.now()
    const timer=setInterval(()=>setElapsed(Math.floor((Date.now()-start)/1000)),1000)
    return ()=>clearInterval(timer)
  },[])
  return <section className="workspace-status">
    <small>LIVE WORKSPACE · {location.hostname}</small>
    <h2 role="status">{!navigator.onLine?'Network offline':error?'Connection interrupted':'Checking availability'}</h2>
    <p>{last?'Last successful check at '+new Date(last).toLocaleTimeString():'No successful check this session.'}</p>
    <progress aria-label="Connection check in progress" />
    <p>{elapsed}s elapsed · {attempts} failed checks</p>
    <p>{navigator.onLine?'A free server may need time to wake up. Checks retry automatically.':'Reconnect to resume availability checks.'} Changes cannot be saved from this screen.</p>
    {error && <button type="button" onClick={()=>location.reload()}>Workspace unavailable · Retry</button>}
    {error && isWriter(location.origin) && <a href="https://aiops-recovery-production.up.railway.app/" rel="noreferrer">Open training data · local changes only</a>}
  </section>
}

export function SessionBoundary({ children }) {
  const [state, set] = useState(null)
  const [checks, updateChecks] = useState({last:null,attempts:0})
  useEffect(() => {
    let active = true
    let checking = false
    let failures = 0
    let configured
    let retry
    async function check() {
      if (!active || checking || document.hidden) return
      checking = true
      try {
        const next = await auth('session')
        configured = next.recovery_origin
        if (isWriter(location.origin) && !(await health())) throw Error('Not ready')
        failures = 0
        clearTimeout(retry)
        if (active) {updateChecks({last:Date.now(),attempts:0});set(next)}
      } catch {
        if (!active) return
        updateChecks(c=>({...c,attempts:c.attempts+1}))
        if (isWriter(location.origin) && navigator.onLine) {
          const target = destination(location.origin, configured, ++failures, true)
          if (target) {
            location.replace(target)
            return
          }
          clearTimeout(retry)
          retry = setTimeout(check, 5000)
        }
        if (active)
          set((prev) =>
            prev?.enabled
              ? { ...prev, user: null, error: true }
              : location.pathname.startsWith('/demo')
                ? { error: true }
                : { enabled: false },
          )
      } finally {
        checking = false
      }
    }
    check()
    const timer = setInterval(check, 30000)
    window.addEventListener('focus', check)
    return () => {
      active = false
      clearInterval(timer)
      clearTimeout(retry)
      window.removeEventListener('focus', check)
    }
  }, [])
  if (!state)
    return (
      <div className="account-entry" role="status">
        <WorkspaceStatus {...checks}/>
      </div>
    )
  if (state.error)
    return (
      <div className="account-entry">
        <WorkspaceStatus error {...checks}/>
        {state.recovery_origin && (
          <a style={{color:'#a4f4db'}} href={state.recovery_origin + '/demo#investigate'}>
            Open the read-only recovery workspace
          </a>
        )}
      </div>
    )
  if (!state.enabled) return children
  const done = (user) => {
    set((prev) => ({ ...prev, enabled: true, user }))
    if (!user && location.search.includes('mode=mobile-admin'))
      history.replaceState({}, '', location.pathname)
  }
  if (!state.user) return <Login done={done} mode={state.mode} recovery={state.recovery} backup={state.backup_sso} />
  return (
    <Identity.Provider
      key={state.user.username + state.user.role}
      value={{
        user: { ...state.user, recovery: !!state.recovery },
        done,
        mode: state.mode,
        authenticator: state.authenticator,
      }}
    >
      {state.recovery && <div role="status" style={{padding:'10px',background:'#104341',color:'#d1fff5',textAlign:'center'}}>Recovery workspace · Read-only access · Viewer SSO
        {state.snapshot_at && <span> · Snapshot from {new Date(state.snapshot_at).toUTCString()}. Recent changes may be missing.</span>}
        {' '}<a style={{color:'#a4f4db'}} href={primary + '/demo#investigate'}>Check primary</a>
      </div>}
      {children}
    </Identity.Provider>
  )
}

export function AccountButton() {
  const ctx = useContext(Identity)
  const modal = useRef(null)
  const [tab, choose] = useState(null)
  const [rows, load] = useState([])
  const [message, say] = useState('')
  const [busy, wait] = useState(false)
  const [edit, select] = useState(null)
  if (!ctx) return null
  const { user, done } = ctx
  async function show(name) {
    choose(name)
    select(null)
    say('')
    load([])
    if (name === 'profile' || name === 'security') return
    wait(true)
    try {
      load(await auth(name))
    } catch (e) {
      say(e.message)
    } finally {
      wait(false)
    }
  }
  async function save(e) {
    e.preventDefault()
    const form = e.currentTarget
    const values = Object.fromEntries(new FormData(form))
    wait(true)
    say('')
    try {
      if (tab === 'profile') {
        await auth('password', 'POST', values)
        done(null)
      } else {
        if (edit) {
          values.active = values.active === 'on'
          if (!values.password) delete values.password
        }
        await auth(
          edit ? 'users/' + edit.username : 'users',
          edit ? 'PATCH' : 'POST',
          values,
        )
        form.reset()
        await show('users')
        say(
          edit
            ? 'Access saved. Previous sessions revoked.'
            : 'Account created.',
        )
      }
    } catch (err) {
      say(err.message)
    } finally {
      wait(false)
    }
  }
  async function logout() {
    try {
      const result = await auth('logout', 'POST')
      done(null)
      if (result.end_session) window.location.assign(result.end_session)
    } catch (err) {
      say(err.message)
    }
  }
  return (
    <>
      <button
        type="button"
        aria-label="Workspace account"
        title={user.username + ' · ' + user.role}
        onClick={() => {
          show('profile')
          modal.current.showModal()
        }}
      >
        <CircleUserRound size={19} />
      </button>
      {createPortal(
        <dialog
          className="account-modal"
          ref={modal}
          aria-label="Workspace access"
          onClose={() => choose(null)}
        >
          <div className="account-head">
            <strong>
              {user.username} · {user.role}
            </strong>
            <button
              aria-label="Close account"
              onClick={() => modal.current.close()}
            >
              <X size={18} />
            </button>
          </div>
          <p>{descriptions[user.role]}</p>
          <div className="account-tabs">
            {(user.role === 'admin'
              ? ['profile', 'security', 'users', 'audit']
              : ['profile', 'security']
            ).map((t) => (
              <button
                key={t}
                disabled={busy}
                aria-pressed={tab === t}
                onClick={() => show(t)}
              >
                {t === 'users'
                  ? 'Team'
                  : t === 'audit'
                    ? 'Access log'
                    : t === 'security'
                      ? 'Security'
                      : 'Profile'}
              </button>
            ))}
            <button onClick={logout}>
              <LogOut size={14} /> Sign out
            </button>
          </div>
          <p role="status">{message}</p>
          {tab === 'security' && <SecurityPanel {...ctx} />}
          {tab === 'profile' && ctx.mode === 'sso' && (
            <p>
              Your organization manages passwords and multi-factor
              authentication.
            </p>
          )}
          {tab === 'profile' && ctx.mode !== 'sso' && (
            <form className="account-form" onSubmit={save}>
              <label>
                Current password
                <input
                  type="password"
                  name="current"
                  required
                  autoComplete="current-password"
                />
              </label>
              <label>
                New password · 15 characters minimum
                <input
                  type="password"
                  name="password"
                  minLength={15}
                  maxLength={128}
                  required
                  autoComplete="new-password"
                />
              </label>
              <button className="account-primary" disabled={busy}>
                Change password and sign out everywhere
              </button>
            </form>
          )}
          {tab === 'users' && (
            <>
              <form
                className="account-form"
                onSubmit={save}
                key={edit?.username || 'new'}
              >
                {edit ? (
                  <strong>Update {edit.username}</strong>
                ) : (
                  <label>
                    New username
                    <input
                      required
                      name="username"
                      autoComplete="off"
                      pattern="[a-z][a-z0-9_.\-]{2,47}"
                      placeholder="e.g. alex"
                    />
                  </label>
                )}
                <label>
                  Role
                  <select name="role" defaultValue={edit?.role || 'viewer'}>
                    {Object.keys(descriptions).map((r) => (
                      <option key={r}>{r}</option>
                    ))}
                  </select>
                </label>
                {ctx.mode === 'sso' ? (
                  <small>
                    Organization sign-in requires the identity administrator to
                    link the new username to a provider subject.
                  </small>
                ) : (
                  <label>
                    {edit ? 'Reset password · optional' : 'Initial password'}
                    <input
                      type="password"
                      autoComplete="new-password"
                      name="password"
                      required={!edit}
                      minLength={15}
                      maxLength={128}
                      placeholder="15 characters minimum"
                    />
                  </label>
                )}
                {edit && (
                  <label>
                    <input
                      type="checkbox"
                      name="active"
                      defaultChecked={edit.active}
                    />{' '}
                    Account enabled
                  </label>
                )}
                <button disabled={busy} className="account-primary">
                  {edit ? 'Save and revoke sessions' : 'Create account'}
                </button>
                {edit && (
                  <button type="button" onClick={() => select(null)}>
                    Cancel
                  </button>
                )}
              </form>
              {rows.map((r) => (
                <div className="account-row" key={r.username}>
                  <span>
                    {r.username} · {r.role}
                    {!r.active ? ' · suspended' : ''}
                  </span>
                  {r.username !== user.username && (
                    <button
                      disabled={busy}
                      onClick={() => {
                        select(r)
                        say('')
                        modal.current.scrollTop = 0
                      }}
                    >
                      Edit
                    </button>
                  )}
                </div>
              ))}
            </>
          )}
          {tab === 'audit' &&
            rows.map((r) => (
              <div className="account-log" key={r.id}>
                <small>
                  {new Date(r.happened_at).toLocaleString()} · {r.actor}
                </small>
                <div>
                  {r.action} {r.subject} · {r.outcome}
                </div>
              </div>
            ))}
        </dialog>,
        document.body,
      )}
    </>
  )
}

function SecurityPanel({ user, done, mode, authenticator }) {
  const [ticket, change] = useState(null)
  const [codes, save] = useState([])
  const [busy, wait] = useState(false)
  const [error, fail] = useState('')
  const [editing, edit] = useState(false)
  async function submit(e) {
    e.preventDefault()
    const form = e.currentTarget
    const values = Object.fromEntries(new FormData(form))
    wait(true)
    fail('')
    try {
      if (ticket) {
        const result = await auth('mfa/confirm', 'POST', {
          setup: ticket.setup,
          code: values.code,
        })
        save(result.codes)
        change(null)
        edit(false)
        done({
          ...user,
          mfa: true,
          auth_method: user.auth_method === 'sso' ? 'sso' : 'totp',
        })
      } else if (user.mfa) {
        await auth('mfa/disable', 'POST', values)
        done({
          ...user,
          mfa: false,
          auth_method: user.auth_method === 'sso' ? 'sso' : 'password',
        })
        edit(false)
      } else {
        change(await auth('mfa/setup', 'POST', values))
      }
      form.reset()
    } catch (err) {
      fail(err.message)
    } finally {
      wait(false)
    }
  }
  async function revoke() {
    wait(true)
    try {
      await auth('revoke', 'POST')
      done(null)
    } catch (err) {
      fail(err.message)
    } finally {
      wait(false)
    }
  }
  const method = {
    totp: 'Authenticator app',
    sso: 'Organization SSO with MFA',
    password: 'Password',
    recovery: 'Recovery code',
  }[user.auth_method]
  return (
    <section className="account-security">
      <div className="account-row">
        <ShieldCheck size={20} />
        Signed in with {method}
      </div>
      {mode !== 'sso' && authenticator && (
        <div className="account-row">
          <strong>Authenticator app · {user.mfa ? 'Enabled' : 'Off'}</strong>
          {!editing && !codes.length && (
            <button onClick={() => edit(true)}>
              {user.mfa ? 'Turn off' : 'Set up MFA'}
            </button>
          )}
        </div>
      )}
      {mode === 'sso' && (
        <p>
          Your identity provider verifies MFA. Signing out here ends workspace
          sessions only.
        </p>
      )}
      {editing && (
        <form
          className="account-form"
          onSubmit={submit}
          key={ticket ? 'confirm' : 'start'}
        >
          {ticket ? (
            <>
              <p>
                Scan this QR code with your authenticator app within five
                minutes. Keep the setup key private.
              </p>
              <QRCodeSVG
                value={ticket.uri}
                size={178}
                marginSize={4}
                title="Authenticator setup"
              />
              <details>
                <summary>Manual setup key</summary>
                <code>{ticket.secret}</code>
              </details>
            </>
          ) : (
            <label>
              Current password
              <input
                type="password"
                required
                autoComplete="current-password"
                name="current"
              />
            </label>
          )}
          {(user.mfa || ticket) && (
            <label>
              {user.mfa
                ? 'Fresh authenticator or recovery code'
                : 'Six-digit authenticator code'}
              <input
                name="code"
                required
                autoComplete="one-time-code"
                maxLength={ticket ? 6 : 48}
              />
            </label>
          )}
          <small>Changing MFA signs out all other sessions.</small>
          <button className="account-primary" disabled={busy}>
            {ticket
              ? 'Confirm and enable MFA'
              : user.mfa
                ? 'Disable MFA and delete recovery codes'
                : 'Get setup code'}
          </button>
          <button
            type="button"
            disabled={busy}
            onClick={() => {
              edit(false)
              change(null)
              fail('')
            }}
          >
            Cancel
          </button>
        </form>
      )}
      {codes.length > 0 && (
        <div className="account-form">
          <p>
            Save these eight single-use recovery codes in a password manager
            before closing. They appear only once.
          </p>
          <pre>{codes.join('\n')}</pre>
          <button className="account-primary" onClick={() => save([])}>
            I saved my recovery codes
          </button>
        </div>
      )}
      {error && <p role="alert">{error}</p>}
      {!editing && !codes.length && (
        <button disabled={busy} onClick={revoke}>
          Sign out on all devices
        </button>
      )}
    </section>
  )
}
