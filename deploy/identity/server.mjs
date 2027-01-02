import {ceremonies} from './passkeys.mjs'
import {passkeyRepository, Adapter, ready, attempt, acceptStep} from './store.mjs'
import http from 'node:http'
import { scrypt, timingSafeEqual, createPrivateKey } from 'node:crypto'
import { promisify } from 'node:util'
import { Provider } from 'oidc-provider'
import { TOTP } from 'otpauth'
import { readFileSync } from 'node:fs'

const { RENDER_EXTERNAL_URL: issuer, CLIENT_SECRET, COOKIE_KEY, SUBJECT, OTP_SECRET,
  PASSWORD_DIGEST, PASSWORD_SALT, WORKSPACE_ORIGIN, PORT = '10000' } = process.env
if (![issuer, WORKSPACE_ORIGIN].every(value => /^https:\/\/[a-z0-9.-]+$/.test(value))
    || [CLIENT_SECRET, COOKIE_KEY, SUBJECT, OTP_SECRET, PASSWORD_DIGEST, PASSWORD_SALT]
      .some(value => !value || value.length < 24)) throw Error('Identity configuration incomplete')

await ready()
const key = createPrivateKey({key:JSON.parse(process.env.SIGNING_JWK),format:'jwk'})
if (key.asymmetricKeyType !== 'rsa' || key.asymmetricKeyDetails.modulusLength < 2048)
  throw Error('Invalid issuer signing key')
const clientId = 'aiops-workspace'
const accounts = new Map([['reviewer', {subject:SUBJECT,secret:OTP_SECRET,salt:PASSWORD_SALT,digest:PASSWORD_DIGEST}]])
const subjects = new Set([SUBJECT])
for (const user of JSON.parse(process.env.ADDITIONAL_IDENTITIES || '[]')) {
  if (!/^[a-z0-9_.-]{3,48}$/.test(user.username) || accounts.has(user.username) ||
      !/^[a-zA-Z0-9_-]{24,128}$/.test(user.subject) || subjects.has(user.subject) ||
      !/^[A-Z2-7]{32}$/.test(user.secret) || !/^[a-f0-9]{64}$/.test(user.digest) ||
      !/^[a-zA-Z0-9_-]{24,128}$/.test(user.salt)) throw Error('Invalid additional identity')
  accounts.set(user.username,user)
  subjects.add(user.subject)
}
const clients = new Map([[clientId,{origin:WORKSPACE_ORIGIN, secret:CLIENT_SECRET}]])
const {RECOVERY_ORIGIN, RECOVERY_CLIENT_SECRET} = process.env
if (RECOVERY_ORIGIN || RECOVERY_CLIENT_SECRET) {
  if (!/^https:\/\/[a-z0-9.-]+$/.test(RECOVERY_ORIGIN) || !RECOVERY_CLIENT_SECRET ||
      RECOVERY_CLIENT_SECRET.length < 40 || RECOVERY_CLIENT_SECRET === CLIENT_SECRET ||
      RECOVERY_ORIGIN === WORKSPACE_ORIGIN) throw Error('Invalid recovery client')
  clients.set('aiops-recovery',{origin:RECOVERY_ORIGIN,secret:RECOVERY_CLIENT_SECRET})
}
const {WEST_ORIGIN, WEST_CLIENT_SECRET} = process.env
if (WEST_ORIGIN || WEST_CLIENT_SECRET) {
  if (!/^https:\/\/[a-z0-9.-]+$/.test(WEST_ORIGIN) || !WEST_CLIENT_SECRET ||
      WEST_CLIENT_SECRET.length < 40 || [CLIENT_SECRET,RECOVERY_CLIENT_SECRET].includes(WEST_CLIENT_SECRET)
      || [WORKSPACE_ORIGIN,RECOVERY_ORIGIN].includes(WEST_ORIGIN)) throw Error('Invalid second workspace')
  clients.set('aiops-west',{origin:WEST_ORIGIN,secret:WEST_CLIENT_SECRET})
}
const provider = new Provider(issuer, {
  adapter: Adapter,
  clients: Array.from(clients, ([id,client]) => ({ client_id: id, client_secret: client.secret,
    redirect_uris: [client.origin + '/api/v1/auth/oidc/callback'],
    grant_types: ['authorization_code'], response_types: ['code'],
    token_endpoint_auth_method: 'client_secret_basic', id_token_signed_response_alg:'RS256' })),
  jwks: { keys: [{ ...key.export({format:'jwk'}), use:'sig', alg:'RS256' }] },
  claims: { openid: ['sub', 'amr'] },
  responseTypes: ['code'], scopes: ['openid'], pkce: { required: () => true },
  features: { devInteractions: { enabled: false }, registration: { enabled: false },
    rpInitiatedLogout: {enabled:true,
      async logoutSource(ctx, form) {
        ctx.body = `<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
          <title>Sign out · AIOps</title><style>body{background:#07131b;color:white;font:16px system-ui;text-align:center;margin:18vh auto;padding:24px}button{background:#9becdd;color:#102132;font:inherit;padding:12px 20px;margin:8px;border:none;border-radius:10px;cursor:pointer}</style>
          <h1>End your SSO session?</h1><p>Sign out of the identity service too if you use a shared device.</p>
          ${form}<button autofocus type="submit" form="op.logoutForm" value="yes" name="logout">End SSO session</button>
          <button type="submit" form="op.logoutForm">Keep SSO active</button></html>`
      },
      async postLogoutSuccessSource(ctx) { ctx.redirect(WORKSPACE_ORIGIN+'/demo') }
    } },
  cookies: { keys: [COOKIE_KEY], long: {secure:true}, short: {secure:true} },
  ttl: { Session: 900, Interaction: 300, AccessToken: 180, IdToken: 180, Grant: 900, AuthorizationCode: 60 },
  interactions: { url: (_, interaction) => '/signin/' + interaction.uid },
  async findAccount(_, sub) {
    if (subjects.has(sub)) return {accountId: sub, async claims() { return {sub} }}
  },
})
provider.proxy = true
const protocol = provider.callback()
const form = readFileSync(new URL('signin.html', import.meta.url), 'utf8')
  .replace('Authenticator code<input', process.env.WEST_ISSUER === 'true' ? 'AIOps West authenticator code<input' : 'Authenticator code<input')
const derive = promisify(scrypt)
let checking = false

const passkeys=ceremonies({issuer,accounts,repository:passkeyRepository,authenticate})
const client=readFileSync(new URL('devices.js',import.meta.url))

async function authenticate(fields,requireCode=true) {
  const now = Date.now()
  const account = accounts.get(fields.get('username'))
  if (checking) return false
  checking = true
  try {
    // Unknown usernames share one bounded bucket and still pay the password verification cost.
    const candidate = account || accounts.get('reviewer')
    if (!(await attempt(account?.subject || 'unknown'))) return false
    const otp = new TOTP({secret:candidate.secret})
    const hash = await derive(fields.get('password') || '', candidate.salt, 32, {N:32768, maxmem:64*1024*1024})
    const token = fields.get('code') || ''
    const delta = /^\d{6}$/.test(token) ? otp.validate({token, timestamp:now, window:1}) : null
    const step = Math.floor(now / 30000) + delta
    if (!timingSafeEqual(hash, Buffer.from(candidate.digest,'hex')) || !account
        || (requireCode && delta === null)) return false
    if (!requireCode) return account.subject
    return await acceptStep(account.subject,step) ? account.subject : false
  } finally { checking = false }
}

async function handler(req, res) {
  res.setHeader('Cache-Control','no-store')
  res.setHeader('Content-Security-Policy',"default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'")
  res.setHeader('Referrer-Policy','no-referrer')
  res.setHeader('X-Content-Type-Options','nosniff')
  res.setHeader('X-Frame-Options','DENY')
  res.setHeader('Permissions-Policy','camera=(), microphone=(), geolocation=()')
  res.setHeader('Cross-Origin-Resource-Policy','same-origin')
  res.setHeader('Strict-Transport-Security','max-age=31536000')
  if (req.url === '/healthz' || req.url === '/.well-known/openid-configuration') {
    try { await ready() } catch { return res.writeHead(503).end('Identity store unavailable') }
    if (req.url === '/healthz') return res.end('ok')
  }
  if (req.headers.host !== new URL(issuer).host) return res.writeHead(400).end()
  if (req.url === '/') return res.writeHead(302,{Location:WORKSPACE_ORIGIN+'/demo'}).end()
  if (req.url==='/devices.js' && req.method==='GET') {
    res.writeHead(200,{'Content-Type':'text/javascript; charset=utf-8'})
    return res.end(client)
  }
  if (!req.url.startsWith('/signin/')) return protocol(req,res)
  // A no-referrer policy strips Origin from browser form posts. Preserve it only on this host.
  res.setHeader('Referrer-Policy','same-origin')
  res.setHeader('Content-Security-Policy',"default-src 'none'; connect-src 'self'; script-src 'self'; style-src 'unsafe-inline'; form-action 'self' "+[...clients.values()].map(c=>c.origin).join(' ')+"; frame-ancestors 'none'; base-uri 'none'")
  const {uid, prompt, params, session} = await provider.interactionDetails(req,res)
  if (req.url !== '/signin/' + uid || !clients.has(params.client_id) || params.scope !== 'openid')
    return res.writeHead(400).end()
  if (prompt.name === 'consent' && subjects.has(session?.accountId) && req.method === 'GET') {
    const grant = new provider.Grant({accountId:session.accountId,clientId:params.client_id})
    grant.addOIDCScope('openid')
    return provider.interactionFinished(req,res,{consent:{grantId:await grant.save()}},{mergeWithLastSubmission:true})
  }
  if (prompt.name !== 'login') return res.writeHead(400).end()
  if (req.method === 'POST') {
    if(req.headers.origin!==issuer) return res.writeHead(403).end()
    if(req.headers['content-type']==='application/json') {
      const chunks=[]
      let size=0
      for await (const chunk of req) {
        if ((size+=chunk.length)>32768) return res.writeHead(413).end()
        chunks.push(chunk)
      }
      res.setHeader('Content-Type','application/json')
      try {
        const body=JSON.parse(Buffer.concat(chunks).toString('utf8'))
        const result=body.action==='finish'?await passkeys.finish(uid,body):await passkeys.begin(uid,body)
        return res.end(JSON.stringify(result))
      } catch {
        res.statusCode=400
        return res.end(JSON.stringify({error:'Unable to verify this device. Use a fresh code or start again.'}))
      }
    }
    if (req.headers['content-type'] !== 'application/x-www-form-urlencoded')
      return res.writeHead(403).end()
    let data = ''
    for await (const chunk of req) {
      data += chunk
      if (data.length > 2048) return res.writeHead(413).end()
    }
    const fields = new URLSearchParams(data)
    if(fields.has('device_grant')) {
      const login=await passkeys.redeem(uid,fields.get('device_grant'))
      return provider.interactionFinished(req,res,{login},{mergeWithLastSubmission:false})
    }
    const accountId = await authenticate(fields)
    if (accountId) {
      return provider.interactionFinished(req,res,{login:{accountId, amr:['pwd','otp','mfa']}},
        {mergeWithLastSubmission:false})
    }
  } else if (req.method !== 'GET') return res.writeHead(405).end()
  res.writeHead(req.method === 'POST' ? 401 : 200,{'Content-Type':'text/html; charset=utf-8'})
  res.end(form.replace('<!--feedback-->',req.method === 'POST' ? 'Check your details and use a fresh code.' : ''))
}
http.createServer({requestTimeout:15000},(req,res) => {
  handler(req,res).catch(() => {
    if (!res.headersSent) res.writeHead(400)
    res.end('Sign-in expired. Start again from the AIOps workspace.')
  })
}).listen(Number(PORT),'0.0.0.0')
