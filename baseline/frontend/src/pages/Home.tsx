import { useEffect, useRef } from 'react'
import type { Evidence } from '../App'
import { Anatomy } from '../components/Anatomy'
import { Link } from '../components/Navigation'
import { SignalField } from '../components/SignalField'
import { count } from '../components/Readout'

const steps = [
  { icon: 'address', title: 'Parse the address', detail: 'Separate the hostname, path and query so the checker can inspect the destination you entered.' },
  { icon: 'signals', title: 'Read the signals', detail: 'Measure twelve features of the URL, including its length, use of digits and number of query parameters.' },
  { icon: 'model', title: 'Run the model', detail: 'Compare those features with patterns learned from labelled phishing and legitimate addresses.' },
  { icon: 'scope', title: 'Report uncertainty', detail: 'Local addresses and link formats with too few training examples can receive an inconclusive result.' },
]

const sources = [
  ['PWD2021', 'Model training'], ['PhiUSIIL', 'Baseline study'], ['JPCERT/CC', 'Phishing reports'],
  ['Japan FSA', 'Bank disclosures'], ['Regional Banks Association of Japan', 'Member directory'],
]

// Read the untransformed section positions. Only the children animate, so a
// card crossing the viewport edge never changes its own scroll progress.
function useLandingMotion(reportStatus: Evidence['status']) {
  const root = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const element = root.current
    if (!element) return
    const preference = window.matchMedia('(prefers-reduced-motion: reduce)')
    const targets = Array.from(element.querySelectorAll<HTMLElement>('[data-scroll]'))
    let frame = 0
    function paint() {
      frame = 0
      if (preference.matches) return
      const height = window.innerHeight
      const values = targets.map(node => {
        const box = node.getBoundingClientRect()
        const start = Number(node.dataset.delay || 0)
        return Math.max(0, Math.min(1, (height * (1 - start) - box.top) / (height * .49)))
      })
      targets.forEach((node, i) => node.style.setProperty('--entered', values[i].toFixed(3)))
    }
    function queue() {
      if (!frame && !preference.matches) frame = requestAnimationFrame(paint)
    }
    function configure() {
      if (!element) return
      element.toggleAttribute('data-motion', !preference.matches)
      if (!preference.matches) paint()
    }
    configure()
    const resize = new ResizeObserver(queue)
    resize.observe(element)
    window.addEventListener('scroll', queue, { passive: true })
    window.addEventListener('resize', queue)
    preference.addEventListener('change', configure)
    return () => {
      cancelAnimationFrame(frame)
      resize.disconnect()
      window.removeEventListener('scroll', queue)
      window.removeEventListener('resize', queue)
      preference.removeEventListener('change', configure)
    }
  }, [reportStatus])
  return root
}

function Pilot({ evidence }: { evidence: Evidence }) {
  const cohort = evidence.status === 'ready' && !evidence.report.synthetic
    ? evidence.report.cohorts.find(item => item.name === 'japan-2026-pilot') : undefined
  const sample = cohort?.overall
  const figures = sample ? [
    [count(sample.n_records), '', 'URLs in the sample'],
    [count(sample.true_positives), ' / ' + count(sample.phishing), 'Phishing links detected'],
    [count(sample.false_positives), ' / ' + count(sample.legitimate), 'Legitimate links flagged'],
  ] : []
  return <section className="pilot-band" aria-labelledby="pilot-title">
    <SignalField variant="mesh" />
    <div className="landing-frame pilot-body">
      <div data-scroll><h2 className="focus-title" id="pilot-title">{sample ? 'Japanese pilot results' : 'Independent evaluation'}</h2></div>
      {sample ? <dl className="pilot-figures">{figures.map(([number, denominator, label], i) =>
        <div key={label} data-scroll data-delay={i * .07}>
          <dt>{label}</dt><dd><span>{number}<small>{denominator}</small></span></dd>
        </div>)}</dl> : <p className="report-note">{evidence.status === 'loading' ? 'Loading the evaluation report…' : 'The Japanese pilot figures are unavailable for this run.'}</p>}
      <Link className="report-link" href="/research">Explore the research <span aria-hidden="true">↗</span></Link>
    </div>
  </section>
}

export function Home({ evidence }: { evidence: Evidence }) {
  const root = useLandingMotion(evidence.status)
  return <div className="landing" ref={root}>
    <section className="scan-hero" aria-labelledby="hero-title">
      <SignalField />
      <div className="landing-frame hero-content">
        <h1 id="hero-title" aria-label="Read the address before you click.">
          <span className="shutter"><span>Read <i>the</i></span></span>
          <span className="shutter"><span>address</span></span>
          <span className="shutter"><span>before <i>you</i></span></span>
          <span className="shutter"><span>click.</span></span>
        </h1>
        <p>Check a URL for phishing using machine learning. The checker reads the address without opening the site.</p>
        <Link className="action" href="/checker">Check a URL <span aria-hidden="true">↗</span></Link>
      </div>
    </section>
    <section className="landing-frame method-panel" aria-labelledby="method-title">
      <div className="method-intro">
        <div data-scroll><h2 className="focus-title" id="method-title">How a link<br />gets checked.</h2></div>
        <div data-scroll><p className="rise-copy">A web address carries clues about its destination. Follow the steps from the link you paste to the estimate you see.</p></div>
      </div>
      <div className="step-grid">{steps.map(step =>
        <div className="step-wrap" data-scroll key={step.icon}>
          <article className="step-card">
            <span aria-hidden="true" className={'step-icon icon-' + step.icon}><b /></span>
            <h3>{step.title}</h3><p>{step.detail}</p>
          </article>
        </div>)}</div>
    </section>
    <section className="anatomy-band" aria-labelledby="anatomy-title">
      <div className="landing-frame split-frame">
        <div><div data-scroll><h2 className="focus-title" id="anatomy-title">Where does<br />a link point?</h2></div>
          <div data-scroll><p className="rise-copy">Select part of the example address to see what it tells you about the destination.</p></div></div>
        <Anatomy />
      </div>
    </section>
    <Pilot evidence={evidence} />
    <section className="sources-band" aria-labelledby="sources-title">
      <div className="landing-frame"><h2 id="sources-title">Research sources</h2>
        <div data-scroll className="source-track"><ul>{sources.map(([name, role]) =>
          <li key={name}><strong>{name}</strong><span>{role}</span></li>)}</ul></div>
      </div>
    </section>
    <section className="closing-band" aria-labelledby="closing-title">
      <div className="landing-frame split-frame">
        <div data-scroll><h2 className="focus-title" id="closing-title">Check a link<br />of your own.</h2></div>
        <div data-scroll><div className="rise-copy"><p>Paste an address to see its actual hostname and the detector’s estimate.</p>
          <Link className="action" href="/checker">Open URL Checker <span aria-hidden="true">↗</span></Link></div></div>
      </div>
    </section>
    <footer className="landing-frame landing-footer"><span>Phishing Detector</span><a href="#main">Back to top ↑</a></footer>
  </div>
}
