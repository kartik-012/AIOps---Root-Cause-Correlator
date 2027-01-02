import { createServer } from 'node:http'
import { readFileSync, readdirSync } from 'node:fs'
import { extname } from 'node:path'
import { createHash } from 'node:crypto'

const types = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.woff2': 'font/woff2',
  '.woff': 'font/woff',
  '.svg': 'image/svg+xml',
  '.png': 'image/png',
}
const files = new Map()
for (const name of [
  'index.html',
  'offline.js',
  ...readdirSync('public/assets').map((n) => 'assets/' + n),
]) {
  const type = types[extname(name)]
  if (!type) throw Error('Unexpected public asset ' + name)
  let body = readFileSync('public/' + name)
  if (name === 'index.html')
    body = Buffer.from(
      body
        .toString()
        .replace('<html lang="en">', '<html lang="en" data-railway="yes">')
        .replace('AIOps · Incident recovery', 'AIOps · Incident Studio'),
    )
  files.set('/' + name, { body, type })
}
files.set('/', files.get('/index.html'))
const revision = createHash('sha256')
  .update(files.get('/offline.js').body)
  .digest('hex')
  .slice(0, 16)
files.set('/ready', {
  body: Buffer.from(
    JSON.stringify({ ready: true, revision, mode: 'public exercises' }),
  ),
  type: 'application/json',
})
createServer((req, res) => {
  const url = req.url.split('?')[0]
  const valid = ['GET', 'HEAD'].includes(req.method)
  const asset = valid && files.get(url)
  res.writeHead(!valid ? 405 : asset ? 200 : 404, {
    'Content-Type': asset?.type || 'text/plain',
    'X-Content-Type-Options': 'nosniff',
    'X-Frame-Options': 'DENY',
    'Referrer-Policy': 'no-referrer',
    'Strict-Transport-Security': 'max-age=31536000',
    'Permissions-Policy':
      'camera=(), microphone=(), geolocation=(), payment=()',
    'Cross-Origin-Opener-Policy': 'same-origin',
    'Cross-Origin-Resource-Policy': 'same-origin',
    'Content-Security-Policy':
      "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src 'self'; connect-src 'self'; worker-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'; form-action 'none'",
    'Cache-Control':
      asset && url.startsWith('/assets/')
        ? 'public,max-age=31536000,immutable'
        : 'no-store',
  })
  res.end(req.method === 'HEAD' ? undefined : asset?.body || 'Unavailable')
}).listen(Number(process.env.PORT || 8080), '::')
