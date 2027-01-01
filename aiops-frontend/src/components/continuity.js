// Restrict automatic transfers to this deployment. Never forward request bodies or URL parameters.
export const primary = 'https://aiops-investigation.onrender.com'
export const recovery = 'https://aiops-recovery-room.onrender.com'
export const west = 'https://aiops-operations-west.onrender.com'
export const entry = 'https://aiops-recovery-012-e5e1a3.web.app'
export const alternateEntry = 'https://kartik-012.github.io/AIOps---Root-Cause-Correlator'
export const isWriter = origin => origin === primary || origin === west
export function destination(origin, configured, failures, online) {
  if (!online || !isWriter(origin) || (configured && configured !== recovery) || failures < 2) return null
  return entry + '/'
}
export async function health() {
  const result = await fetch('/ready', { cache: 'no-store', credentials:'omit',
    redirect:'error', signal:AbortSignal.timeout(10000) })
  return result.ok && (await result.json()).ready === true
}
