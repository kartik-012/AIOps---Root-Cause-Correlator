// Restrict automatic transfers to this deployment. Never forward request bodies or URL parameters.
export const primary = 'https://aiops-investigation.onrender.com'
export const recovery = 'https://aiops-recovery-room.onrender.com'
export function destination(origin, configured, failures, online) {
  if (!online || origin !== primary || (configured && configured !== recovery) || failures < 2) return null
  return recovery + '/demo#investigate'
}
export async function health() {
  const result = await fetch('/ready', { cache: 'no-store', credentials:'omit',
    redirect:'error', signal:AbortSignal.timeout(10000) })
  return result.ok && (await result.json()).ready === true
}
