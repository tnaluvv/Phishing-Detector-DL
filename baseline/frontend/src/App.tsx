import { useEffect, useRef, useState } from 'react'
import { getResearch, type ResearchReport } from './api/client'
import { useChecker } from './api/useChecker'
import { Header, Link, Navigate } from './components/Navigation'
import { Home } from './pages/Home'
import { Checker } from './pages/Checker'
import { Research } from './pages/Research'

export type Evidence = { status: 'loading' | 'unavailable' } | { status: 'ready'; report: ResearchReport }
const pageTitles: Record<string, string> = { '/': 'Home', '/checker': 'URL Checker', '/research': 'Research' }
const currentPath = () => window.location.pathname.replace(/\/+$/, '') || '/'

export function App() {
  const [path, setPath] = useState(currentPath)
  const checker = useChecker()
  const [evidence, setEvidence] = useState<Evidence>({ status: 'loading' })
  const [researchRequest, setResearchRequest] = useState(0)
  const main = useRef<HTMLElement>(null)
  const previousPath = useRef(path)

  useEffect(() => {
    const onPop = () => setPath(currentPath())
    window.addEventListener('popstate', onPop)
    return () => window.removeEventListener('popstate', onPop)
  }, [])

  useEffect(() => {
    document.title = (pageTitles[path] ?? 'Page not found') + ' · Phishing Detector'
    if (previousPath.current !== path) {
      main.current?.focus({ preventScroll: true })
      window.scrollTo(0, 0)
      previousPath.current = path
    }
  }, [path])

  useEffect(() => {
    const controller = new AbortController()
    getResearch(controller.signal).then(report => {
      if (!controller.signal.aborted) setEvidence({ status: 'ready', report })
    }).catch(() => {
      if (!controller.signal.aborted) setEvidence({ status: 'unavailable' })
    })
    return () => controller.abort()
  }, [researchRequest])

  function navigate(next: string) {
    if (next === path) return
    window.history.pushState(null, '', next)
    setPath(next)
  }

  function retryResearch() {
    setEvidence({ status: 'loading' })
    setResearchRequest(value => value + 1)
  }

  return <Navigate.Provider value={navigate}>
    <a className="skip" href="#main">Skip to content</a>
    <Header path={path} />
    <main id="main" className={path === '/' ? 'home-container' : 'container'} ref={main} tabIndex={-1}>
      {path === '/' ? <Home evidence={evidence} />
        : path === '/checker' ? <Checker checker={checker} />
        : path === '/research' ? <Research evidence={evidence} retry={retryResearch} />
        : <section className="page"><h1>Page not found</h1><Link className="text-link" href="/">Back to Home</Link></section>}
    </main>
  </Navigate.Provider>
}
