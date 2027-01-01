import { choose, primary, west, archive } from './route.mjs'
const title = document.querySelector('h1')
const retry = document.querySelector('button')
const info = document.querySelector('#info')
const controller = new AbortController()
window.addEventListener('pagehide', () => controller.abort())
async function probe(origin, timeout, stop) {
  const badge = document.querySelector(origin === primary ? '#main' : origin === west ? '#west' : '#backup')
  badge.textContent = 'Checking…'
  try {
    const r = await fetch(origin === west ? archive + '/ready/west' : origin + '/ready', {
      cache:'no-store', credentials:'omit', redirect:'error', referrerPolicy:'no-referrer',
      signal:AbortSignal.any([stop, AbortSignal.timeout(timeout)]),
    })
    if (r.status === 200 && (await r.json()).ready === true) {
      badge.textContent = 'Available'
      return true
    }
  } catch { /* unavailable or cold */ }
  badge.textContent = 'No confirmation'
  return false
}
retry.onclick = () => location.reload()
const target = await choose(probe, ms => new Promise(resolve => setTimeout(resolve, ms)), controller.signal)
if (target && !controller.signal.aborted) {
  title.textContent = target === primary ? 'Opening Singapore…' : target === west ? 'Opening Oregon…' : 'Opening recovery…'
  location.replace(target + '/demo#investigate')
} else {
  title.textContent = 'No ready workspace found'
  info.textContent = 'Check your connection and try again. You can also open any workspace directly.'
  retry.hidden = false
  if (!controller.signal.aborted && navigator.onLine) {
    location.replace('https://kartik-012.github.io/AIOps---Root-Cause-Correlator/#investigate')
  }
}
