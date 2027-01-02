import { useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { MotionConfig, useReducedMotion } from 'framer-motion'
import { Orbit, ArrowUpRight, RadioTower } from 'lucide-react'
import '../src/styles.css'
import Preview from '../src/preview/Preview'
import Studio from '../src/studio/Studio'
import Room from '../src/investigate/Room'
import { choose, probe, sites, target } from './routes.mjs'
import { fromFixture } from './records.mjs'
import './recovery.css'

const fixtures = import.meta.glob('../../backend/tests/fixtures/synthetic_scenarios/0[1-8]_*.json',{eager:true,import:'default'})
const library = Object.values(fixtures).map(fromFixture).sort((a,b)=>a.incident.id.localeCompare(b.incident.id))

function Entry() {
  const [checks,update]=useState(['Preferred','Alternate','Read-only'])
  useEffect(()=>{
    const control=new AbortController()
    const stop=()=>control.abort()
    // Do not redirect someone who has already started an exercise.
    window.addEventListener('hashchange',stop)
    window.addEventListener('pagehide',stop)
    choose(probe,control.signal,(idx,label)=>update(old=>old.map((x,i)=>idx===i?label:x)))
      .then(i=>{
        if(control.signal.aborted) return
        if(i!==null) location.replace(target(i))
        else location.replace('#investigate')
      })
    if(!navigator.onLine) location.replace('#investigate')
    return ()=>{stop();window.removeEventListener('hashchange',stop);window.removeEventListener('pagehide',stop)}
  },[])
  return <main className="dr-entry">
    <header><Orbit size={32}/> AIOps <span>ROOT CAUSE CORRELATOR</span></header>
    <article>
      <small><RadioTower size={16}/> WORKSPACE STATUS</small>
      <h1>Finding a workspace</h1>
      <p>We’ll open a live service when it responds. If all three are offline, you can still investigate eight sample incidents on this device.</p>
      <section aria-live="polite">{sites.map(([name],i)=><a key={name} href={target(i)}>{name}<span>{checks[i]} <ArrowUpRight size={16}/></span></a>)}</section>
      <nav><a href="#studio">Incident Studio</a><a href="#investigate">Explore sample incidents</a><a href="#preview">Play guided replay</a></nav>
    </article>
    <footer>No sign-in required for samples. Only the live workspaces accept credentials.</footer>
  </main>
}

function Workspace() {
  const [route,change]=useState(location.hash)
  const [preference,toggle]=useState(null)
  const reduced=useReducedMotion()
  const still=preference??Boolean(reduced)
  useEffect(()=>{
    const sync=()=>{change(location.hash);window.scrollTo(0,0)}
    window.addEventListener('hashchange',sync)
    return ()=>window.removeEventListener('hashchange',sync)
  },[])
  const railway=document.documentElement.dataset.railway
  if(route==='#studio'||(!route&&railway))return <Studio still={still} toggle={toggle} railway={railway}/>
  if(railway&&route==='#connect')return <main className="dr-entry"><a href="https://aiops-recovery-012-e5e1a3.web.app/">Check live workspaces ↗</a></main>
  if(!route || route==='#connect') return <Entry/>
  return <MotionConfig reducedMotion={still?'always':'never'}>
    <nav className="dr-strip"><strong>Sample workspace</strong><span>Local evidence only · No live writes</span>
      <a href="#studio">Studio</a><a href="#preview">Replay</a><a href="#investigate">Incidents</a><a href="#connect">Try live ↗</a>
    </nav>
    {route.startsWith('#preview')?<Preview still={still} toggle={toggle} training/>:
     <Room still={still} toggle={toggle} library={library}/>}
  </MotionConfig>
}

if(window.top===window.self) createRoot(document.getElementById('root')).render(<Workspace/>)
if('serviceWorker' in navigator && import.meta.env.PROD)
  navigator.serviceWorker.register('./offline.js',{scope:'./',updateViaCache:'none'}).catch(()=>{})
