import test from 'node:test'
import assert from 'node:assert/strict'
import { readFile, readdir } from 'node:fs/promises'
import vm from 'node:vm'
import { choose, sites, target, probe } from './routes.mjs'
import { fromFixture } from './records.mjs'
import { handoff, lookupRecord, signals } from '../src/investigate/model.js'
import { entry, alternateEntry } from '../src/components/continuity.js'

test('fixed routes select the first usable service or switch to exercises',async ()=>{
  assert.equal(entry,'https://aiops-recovery-012-e5e1a3.web.app')
  assert.equal(alternateEntry+'/', 'https://kartik-012.github.io/AIOps---Root-Cause-Correlator/')
  for(const i of [0,1,2,null]){
    const visited=[]
    const choice=await choose(async origin=>{
      visited.push(origin)
      if(i===null) throw Error('offline')
      return origin===sites[i][1]
    },new AbortController().signal)
    assert.equal(choice,i)
    if(i===0)assert.equal(visited.length,1)
    if(i!==null)assert.equal(target(choice),sites[i][1]+'/demo#investigate')
  }
  assert.throws(()=>target('0'))
})

test('stale availability does not end an active exercise',async ()=>{
  const c=new AbortController()
  let count=0
  assert.equal(await choose(async()=>{count++;c.abort();return true},c.signal),null)
  assert.equal(count,1)
})
test('readiness requires a positive boolean without redirect, credentials or referrer',async t=>{
  const response=t.mock.method(globalThis,'fetch',async(url,o)=>{
    assert.equal(url,sites[0][1]+'/ready')
    assert.equal(o.credentials,'omit')
    assert.equal(o.referrerPolicy,'no-referrer')
    assert.equal(o.redirect,'error')
    return Response.json({ready:"true"})
  })
  assert.equal(await probe(sites[0][1]),false)
  assert.equal(response.mock.callCount(),1)
})
test('all eight exercises produce local evidence and handoffs',async ()=>{
  const dir=new URL('../../backend/tests/fixtures/synthetic_scenarios/',import.meta.url)
  const files=(await readdir(dir)).filter(n=>/^0[1-8]_.*\.json$/.test(n))
  assert.equal(files.length,8)
  const ids=new Set()
  for(const file of files){
    const data=fromFixture(JSON.parse(await readFile(new URL(file,dir))))
    const d=data.incident
    ids.add(d.id)
    assert.ok(signals(d).length>0)
    assert.ok(lookupRecord(d,data,'Which service triggered first?').includes('UTC'))
    assert.ok(handoff(data).includes(d.root_cause_service_name))
    assert.ok(!handoff(data).includes('undefined'))
  }
  assert.equal(ids.size,8)
})
test('production worker serves only the offline manifest and leaves unrelated caches intact',async ()=>{
  const src=await readFile(new URL('./dist/offline.js',import.meta.url),'utf8')
  const scope=entry+'/'
  const listeners={},saved=new Set(),deleted=[]
  const cache={
    async addAll(requests){for(const r of requests){
      assert.ok(r.url.startsWith(scope))
      assert.match(r.url.slice(scope.length),/^(index\.html|assets\/[\w.-]+\.(css|js|woff2))$/)
      assert.equal(r.credentials,'omit')
      saved.add(r.url)
    }},
    async match(url){return saved.has(url)?url:null}
  }
  const stale='aiops-samples-'+scope+':old'
  const caches={open:async()=>cache,keys:async()=>[stale,'other'],delete:async k=>deleted.push(k)}
  const self={registration:{scope},clients:{claim:async()=>{}},addEventListener:(k,f)=>{listeners[k]=f}}
  vm.runInNewContext(src,{self,caches,URL,Request})
  let pending
  for(const event of ['install','activate']){
    listeners[event]({waitUntil:p=>{pending=p}})
    await pending
  }
  assert.deepEqual(deleted,[stale])
  const request=(url,method='GET')=>{
    let result
    listeners.fetch({request:{url,method},respondWith:r=>{result=r}})
    return result
  }
  assert.equal(await request(scope),scope+'index.html')
  assert.ok(saved.size>3)
  for(const url of saved)assert.equal(await request(url),url)
  for(const url of [scope+'api/incidents',scope+'?code=test',sites[0][1]+'/ready',scope+'auth'])
    assert.equal(request(url),undefined)
  assert.equal(request(scope,'POST'),undefined)
})
