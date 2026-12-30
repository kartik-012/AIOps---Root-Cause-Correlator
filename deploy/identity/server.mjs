import {Adapter, ready, attempt, acceptStep} from './store.mjs'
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
const provider = new Provider(issuer, {
  adapter: Adapter,
  clients: [{ client_id: clientId, client_secret: CLIENT_SECRET,
    redirect_uris: [WORKSPACE_ORIGIN + '/api/v1/auth/oidc/callback'],
    grant_types: ['authorization_code'], response_types: ['code'],
    token_endpoint_auth_method: 'client_secret_basic', id_token_signed_response_alg:'RS256' }],
  jwks: { keys: [{ ...key.export({format:'jwk'}), use:'sig', alg:'RS256' }] },
  claims: { openid: ['sub', 'amr'] },
  responseTypes: ['code'], scopes: ['openid'], pkce: { required: () => true },
  features: { devInteractions: { enabled: false }, registration: { enabled: false } },
  cookies: { keys: [COOKIE_KEY], long: {secure:true}, short: {secure:true} },
  ttl: { Session: 900, Interaction: 300, AccessToken: 180, IdToken: 180, Grant: 900, AuthorizationCode: 60 },
  interactions: { url: (_, interaction) => '/signin/' + interaction.uid },
  async findAccount(_, sub) {
    if (sub === SUBJECT) return {accountId: sub, async claims() { return {sub} }}
  },
})
provider.proxy = true
const protocol = provider.callback()
const otp = new TOTP({secret: OTP_SECRET})
const form = readFileSync(new URL('signin.html', import.meta.url), 'utf8')
const derive = promisify(scrypt)
let checking = false

async function authenticate(fields) {
  const now = Date.now()
  if (checking || !(await attempt(SUBJECT))) return false
  checking = true
  try {
    const hash = await derive(fields.get('password') || '', PASSWORD_SALT, 32, {N:32768, maxmem:64*1024*1024})
    const token = fields.get('code') || ''
    const delta = /^\d{6}$/.test(token) ? otp.validate({token, timestamp:now, window:1}) : null
    const step = Math.floor(now / 30000) + delta
    if (!timingSafeEqual(hash, Buffer.from(PASSWORD_DIGEST,'hex')) || fields.get('username') !== 'reviewer'
        || delta === null) return false
    return acceptStep(SUBJECT,step)
  } finally { checking = false }
}

async function handler(req, res) {
  res.setHeader('Cache-Control','no-store')
  res.setHeader('Referrer-Policy','no-referrer')
  res.setHeader('X-Content-Type-Options','nosniff')
  res.setHeader('X-Frame-Options','DENY')
  res.setHeader('Strict-Transport-Security','max-age=31536000')
  if (req.url === '/healthz') return res.end('ok')
  if (req.headers.host !== new URL(issuer).host) return res.writeHead(400).end()
  if (req.url === '/') return res.writeHead(302,{Location:WORKSPACE_ORIGIN+'/demo'}).end()
  if (!req.url.startsWith('/signin/')) return protocol(req,res)
  // A no-referrer policy strips Origin from browser form posts. Preserve it only on this host.
  res.setHeader('Referrer-Policy','same-origin')
  res.setHeader('Content-Security-Policy',"default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'")
  const {uid, prompt, params, session} = await provider.interactionDetails(req,res)
  if (req.url !== '/signin/' + uid || params.client_id !== clientId || params.scope !== 'openid')
    return res.writeHead(400).end()
  if (prompt.name === 'consent' && session?.accountId === SUBJECT && req.method === 'GET') {
    const grant = new provider.Grant({accountId:SUBJECT,clientId})
    grant.addOIDCScope('openid')
    return provider.interactionFinished(req,res,{consent:{grantId:await grant.save()}},{mergeWithLastSubmission:true})
  }
  if (prompt.name !== 'login') return res.writeHead(400).end()
  if (req.method === 'POST') {
    if (req.headers.origin !== issuer || req.headers['content-type'] !== 'application/x-www-form-urlencoded')
      return res.writeHead(403).end()
    let data = ''
    for await (const chunk of req) {
      data += chunk
      if (data.length > 2048) return res.writeHead(413).end()
    }
    if (await authenticate(new URLSearchParams(data))) {
      return provider.interactionFinished(req,res,{login:{accountId:SUBJECT, amr:['pwd','otp','mfa']}},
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
