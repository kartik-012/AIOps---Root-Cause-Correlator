// Read-only check. Simulate provider loss in this process, without disabling deployed services.
import { readdir, readFile } from 'node:fs/promises'
import { createHash } from 'node:crypto'
import assert from 'node:assert/strict'
import { choose, sites, target } from '../aiops-frontend/continuity/routes.mjs'
import { entry as preferred, alternateEntry } from '../aiops-frontend/src/components/continuity.js'
const railway=process.argv.includes('--railway')
const dir=process.env.AIOPS_BUNDLE_URL?new URL(process.env.AIOPS_BUNDLE_URL):new URL('../aiops-frontend/continuity/dist/', import.meta.url)
async function expected(name){
  const data=await readFile(new URL(name,dir))
  if(!railway||name!=='index.html')return data
  return Buffer.from(data.toString().replace('<html lang="en">','<html lang="en" data-railway="yes">').replace('AIOps · Incident recovery','AIOps · Incident Studio'))
}
const entry=railway?"https://aiops-recovery-production.up.railway.app":process.argv.includes('--github') ? alternateEntry : preferred
function checkHeaders(response) {
  if (entry===alternateEntry) return
  if(railway){
    for(const key of ['strict-transport-security','referrer-policy','permissions-policy','cross-origin-opener-policy','cross-origin-resource-policy'])assert.ok(response.headers.get(key),key)
  }
  assert.equal(response.headers.get('x-frame-options'),'DENY')
  assert.equal(response.headers.get('x-content-type-options'),'nosniff')
  assert.ok(response.headers.get('content-security-policy')?.includes("frame-ancestors 'none'"))
}
// The Railway demo navigates to the preferred recovery entry before probing apps.
const origin=new URL(railway?preferred:entry).origin
const get=(url,headers={})=>fetch(url,{headers,credentials:'omit',redirect:'error',signal:AbortSignal.timeout(90000)})
const sha=b=>createHash('sha256').update(b).digest('hex')
const files=['index.html','offline.js',...(await readdir(new URL('assets/',dir))).map(n=>'assets/'+n)]
for(let i=0;i<files.length;i+=4){
  await Promise.all(files.slice(i,i+4).map(async n=>{
    const r=await get(entry+'/'+n)
    assert.equal(r.status,200,n)
    checkHeaders(r)
    assert.equal(sha(Buffer.from(await r.arrayBuffer())),sha(await expected(n)),n)
  }))
}
const root=await get(entry+'/')
checkHeaders(root)
assert.equal(sha(Buffer.from(await root.arrayBuffer())),sha(await expected('index.html')))
console.log(files.length,'public files match the local release')
if(railway){
  const probe=await get(entry+'/ready')
  checkHeaders(probe)
  const status=await probe.json()
  assert.equal(status.revision,sha(await expected('offline.js')).slice(0,16))
  assert.equal(status.ready,true)
  console.log('HTTPS readiness matches release',status.revision)
}
if(!process.argv.includes('--assets-only')){
  const status=new Map()
  for(const [label,site] of sites){
    const r=await get(site+'/ready',{Origin:origin})
    assert.equal(r.status,200,label)
    assert.equal(r.headers.get('access-control-allow-origin'),origin,label)
    assert.equal(r.headers.get('access-control-allow-credentials'),null,label)
    assert.deepEqual(await r.json(),{ready:true})
    const session=await get(site+'/api/v1/auth/session')
    assert.equal(session.status,200)
    const user=await session.json()
    assert.equal(user.user,null)
    assert.equal(user.recovery,site===sites[2][1])
    const restricted=await get(site+'/api/v1/incidents')
    assert.ok([401,403].includes(restricted.status),label+' anonymous access')
    assert.equal(restricted.headers.get('access-control-allow-origin'),null)
    console.log(label,'ready, anonymous access denied',restricted.status)
    status.set(site,true)
  }
  for(const expected of [0,1,2,null]){
    const result=await choose(async url=>status.get(url),new AbortController().signal)
    assert.equal(result,expected)
    console.log('Selected',result===null?entry+'/#investigate':target(result))
    if(result!==null) status.set(sites[result][1],false)
  }
  const router='https://aiops-entry.onrender.com/'
  for(const file of ['index.html','start.js']){
    const deployed=await get(router+file)
    assert.equal(deployed.status,200)
    assert.ok((await deployed.text()).includes(preferred+'/#investigate'))
  }
}
