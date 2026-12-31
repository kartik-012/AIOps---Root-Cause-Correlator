export const primary = 'https://aiops-investigation.onrender.com'
export const archive = 'https://aiops-recovery-room.onrender.com'

// Never use a query string, fragment or response body as a destination.
export async function choose(probe, pause, signal) {
  const check = async (url, timeout) => {
    try { return (await probe(url, timeout, signal)) === true }
    catch { return false }
  }
  if (await check(primary, 12000)) return primary
  if (signal.aborted) return null
  const recovery = check(archive, 85000)
  await pause(2000)
  if (signal.aborted) return null
  if (await check(primary, 55000)) return primary
  if (signal.aborted || !(await recovery)) return null
  if (await check(primary, 5000)) return primary
  return signal.aborted ? null : archive
}
