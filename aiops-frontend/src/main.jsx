import { SessionBoundary, useMember } from './components/Accounts'
import { StrictMode, lazy, Suspense, useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { MotionConfig, useReducedMotion } from 'framer-motion'
import './styles.css'
import './console.css'
import Preview from './preview/Preview'

const Room = lazy(() => import('./investigate/Room'))
const App = lazy(() => import('./App'))
const Mobile = lazy(() =>
  import('./components/AdminGovernanceModal').then((m) => ({
    default: m.MobileAdminStandaloneView,
  })),
)
function Workspace() {
  const recovery = useMember()?.recovery
  const [route, setRoute] = useState(location.hash)
  const systemMotion = useReducedMotion()
  const [choice, toggle] = useState(null)
  const still = choice ?? Boolean(systemMotion)
  useEffect(() => {
    const change = () => {
      setRoute(location.hash)
      window.scrollTo(0, 0)
    }
    window.addEventListener('hashchange', change)
    return () => window.removeEventListener('hashchange', change)
  }, [])
  if (!recovery && new URLSearchParams(location.search).get('mode') === 'mobile-admin')
    return <Mobile />
  const section = route.split('/')[0]
  const Page = recovery ? Room : section === '#console' ? App : section === '#investigate' ? Room : Preview
  return (
    <MotionConfig reducedMotion={still ? 'always' : 'never'}>
      <Page still={still} toggle={toggle} />
    </MotionConfig>
  )
}
createRoot(document.getElementById('root')).render(
  <StrictMode>
    <MotionConfig reducedMotion="user">
      <Suspense fallback={<p role="status">Loading workspace…</p>}>
        <SessionBoundary><Workspace /></SessionBoundary>
      </Suspense>
    </MotionConfig>
  </StrictMode>,
)
