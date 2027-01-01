// No changes to DNS or cloud services. Simulate primary loss in this client only.
import {choose,primary,archive,west} from '../deploy/router/route.mjs'
import assert from 'node:assert/strict'
const router = 'https://aiops-entry.onrender.com'
const release = await fetch(router + '/route.mjs')
assert.equal(release.status,200)
const {readFile} = await import('node:fs/promises')
assert.equal((await release.text()).trim().replaceAll('\r',''),
  (await readFile(new URL('../deploy/router/route.mjs', import.meta.url),'utf8')).trim().replaceAll('\r',''))
for (const outage of [0,1,2]) {
  const target = await choose(async (origin, timeout) => {
    if (outage && origin === primary) throw Error('Simulated unavailability')
    if (origin===west && outage===2) return false
    const res = await fetch(origin===west ? archive+'/ready/west' : origin+'/ready', {headers:{Origin:router},redirect:'error',
      credentials:'omit',signal:AbortSignal.timeout(timeout)})
    assert.equal(res.headers.get('access-control-allow-origin'),router)
    return res.ok && (await res.json()).ready === true
  }, ms=>new Promise(resolve=>setTimeout(resolve,ms)), new AbortController().signal)
  assert.equal(target, [primary,west,archive][outage])
  const status = await fetch(target+'/api/v1/auth/session')
  assert.ok(status.ok)
  const {user,snapshot_at,recovery,mode}=await status.json()
  assert.equal(user,null)
  assert.equal(recovery,outage===2)
  assert.equal(mode, outage===2 ? 'sso' : 'hybrid')
  if(outage===2) assert.ok(Date.now()-Date.parse(snapshot_at)<86400000)
  console.log(outage ? 'Simulated primary outage' : 'Normal availability', target, mode, snapshot_at)
}
