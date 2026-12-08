import type { useChecker } from '../api/useChecker'
import { Result } from '../components/Result'

const samples = [
  { label: 'Course page', url: 'https://www.coursera.org/learn/cyber-threat-hunting' },
  { label: 'Fictional login', url: 'http://secure-account-verify-login.test/login?account=123456&verify=1' },
]

export function Checker({ checker }: { checker: ReturnType<typeof useChecker> }) {
  const { url, edit, submit, scan } = checker
  return <section className="page">
    <header className="page-intro"><h1>URL checker</h1><p>Inspect the address behind a link.</p></header>
    <div className="workspace">
      <form className="url-form" onSubmit={event => { event.preventDefault(); void submit() }}>
        <label htmlFor="website-url">Website URL</label>
        <input id="website-url" type="text" inputMode="url" autoComplete="off" autoCapitalize="off"
          spellCheck={false} placeholder="https://example.test/learn" value={url} dir="ltr"
          aria-invalid={scan.status === 'invalid'}
          aria-describedby={scan.status === 'invalid' ? 'url-help check-error' : 'url-help'}
          onChange={event => edit(event.target.value)} />
        <small id="url-help">Paste the complete HTTP or HTTPS address. The website stays unopened.</small>
        <button className="action" type="submit" disabled={scan.status === 'pending'}>
          {scan.status === 'pending' ? 'Analyzing…' : 'Analyze URL'} <span aria-hidden="true">→</span></button>
        <div className="examples"><span>Try an example</span><div>{samples.map(sample =>
          <button key={sample.label} type="button" onClick={() => edit(sample.url)}>{sample.label}</button>)}</div></div>
      </form>
      <div className="result-region" role="status" aria-live="polite" aria-atomic="true"><Result scan={scan} /></div>
    </div>
  </section>
}
