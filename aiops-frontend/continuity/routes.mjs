export const sites = [
  ['Singapore','https://aiops-investigation.onrender.com'],
  ['Oregon','https://aiops-operations-west.onrender.com'],
  ['Read-only archive','https://aiops-recovery-room.onrender.com']
]
export function target(index) {
  if (![0,1,2].includes(index)) throw Error('Unknown destination')
  return sites[index][1] + '/demo#investigate'
}
export async function probe(origin,signal) {
  const res = await fetch(origin+'/ready',{redirect:'error',cache:'no-store',credentials:'omit',
    referrerPolicy:'no-referrer',signal})
  return res.status===200 && (await res.json()).ready===true
}
// Avoid waking every region on a normal visit. No body or location is forwarded.
export async function choose(check,signal,report=()=>{}) {
  async function test(i,timeout) {
    if(signal.aborted) return false
    report(i,'Checking')
    try {
      const ok = await check(sites[i][1],AbortSignal.any([signal,AbortSignal.timeout(timeout)]))
      if(signal.aborted) return false
      if(ok===true){report(i,'Ready');return true}
    } catch { /* offline, timeouts and unverified responses mean no routing */ }
    if(!signal.aborted) report(i,'Unconfirmed')
    return false
  }
  if(await test(0,9000)) return 0
  if(signal.aborted) return null
  const standby = test(1,65000)
  if(await test(0,45000)) return 0
  if(await standby) return 1
  if(signal.aborted) return null
  return (await test(2,60000)) ? 2 : null
}
