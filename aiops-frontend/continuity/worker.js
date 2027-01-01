// Scope cache entries to this repository. No login, API response or remote probe is cached.
const prefix = 'aiops-samples-' + self.registration.scope + ':'
const name = prefix + '__REVISION__'
const urls = /*manifest*/[].map(x=>new URL(x,self.registration.scope).href)
self.addEventListener('install', event=>{
  event.waitUntil(caches.open(name).then(cache=>cache.addAll(urls.map(url=>
    new Request(url,{cache:'reload',credentials:'omit',redirect:'error'})))))
})
self.addEventListener('activate',event=>{
  event.waitUntil((async()=>{
    for(const key of await caches.keys()) if(key.startsWith(prefix)&&key!==name) await caches.delete(key)
    await self.clients.claim()
  })())
})
self.addEventListener('fetch', event=>{
  const req=event.request
  if(req.method!=='GET')return
  const key=req.url===self.registration.scope?urls[0]:req.url
  if(!urls.includes(key))return
  event.respondWith(caches.open(name).then(async cache=>(await cache.match(key))||fetch(req)))
})
