// Scope cache entries to this repository. No login, API response or remote probe is cached.
const prefix = 'aiops-samples-' + self.registration.scope + ':'
const name = prefix + 'e4ebd3d153a79ad5'
const urls = ["index.html","assets/ibm-plex-mono-cyrillic-400-normal-Dr9Flf8X.woff2","assets/ibm-plex-mono-cyrillic-600-normal-Be5hqYPp.woff2","assets/ibm-plex-mono-cyrillic-ext-400-normal-D3cSlaqY.woff2","assets/ibm-plex-mono-cyrillic-ext-600-normal-tnDtv2Ja.woff2","assets/ibm-plex-mono-extra-400-normal-gv8Odf1B.woff2","assets/ibm-plex-mono-extra-600-normal-C4W-0lYD.woff2","assets/ibm-plex-mono-latin-400-normal-DTeCSTVy.woff2","assets/ibm-plex-mono-latin-600-normal-CFPHnSnT.woff2","assets/ibm-plex-mono-latin-ext-400-normal-DNGzVuFP.woff2","assets/ibm-plex-mono-latin-ext-600-normal-BLuphli-.woff2","assets/ibm-plex-mono-symbols2-400-normal-Dl9Kjps0.woff2","assets/ibm-plex-mono-symbols2-600-normal-BluTEJNQ.woff2","assets/ibm-plex-mono-vietnamese-400-normal-BMInJWCE.woff2","assets/ibm-plex-mono-vietnamese-600-normal-BJTDDQUk.woff2","assets/index-B4qO1ATI.css","assets/index-CbRNSGio.js","assets/inter-cyrillic-ext-wght-normal-BG0jYTdU.woff2","assets/inter-cyrillic-wght-normal-D0yUc97B.woff2","assets/inter-extra-wght-normal-DV7v7bcN.woff2","assets/inter-greek-ext-wght-normal-C3crNfvN.woff2","assets/inter-greek-wght-normal-BtSaepdR.woff2","assets/inter-latin-ext-wght-normal-DZcvxkTI.woff2","assets/inter-latin-wght-normal-CYcOjjCb.woff2","assets/inter-vietnamese-wght-normal-BnELliOh.woff2","assets/space-grotesk-extra-wght-normal-btKxcfyj.woff2","assets/space-grotesk-latin-ext-wght-normal-CwwjJ0q8.woff2","assets/space-grotesk-latin-wght-normal-DricC6y7.woff2","assets/space-grotesk-vietnamese-wght-normal-Czwfwqjg.woff2"].map(x=>new URL(x,self.registration.scope).href)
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
