import { modelName } from '../api/client'
import type { Scan } from '../api/useChecker'

const verdicts = {
  legitimate: { symbol: '✓', title: 'Likely legitimate', meaning: 'The URL patterns resemble legitimate examples in the training data.' },
  phishing: { symbol: '!', title: 'Potential phishing', meaning: 'The URL patterns resemble phishing examples in the training data.' },
  inconclusive: { symbol: '?', title: 'Inconclusive', meaning: 'The checker could not assess this address.' },
}

export function Result({ scan }: { scan: Scan }) {
  if (scan.status === 'complete') {
    const result = scan.result
    const verdict = verdicts[result.verdict]
    return <section className="result" data-verdict={result.verdict}>
      <div className="result-head"><span className="flag" aria-hidden="true">{verdict.symbol}</span>
        {result.verdict === 'inconclusive' ? 'Check result' : 'Model estimate'}</div>
      <h2>{verdict.title}</h2><p>{result.reason ?? verdict.meaning}</p>
      <dl className="checked-details">
        <dt>Actual hostname</dt><dd className="hostname" dir="ltr">{result.hostname}</dd>
        <dt>Checked address</dt><dd dir="ltr">{result.normalized_url}</dd>
      </dl>
      <small>{result.verdict !== 'inconclusive' && modelName(result.model_name) + ' · '}{result.limitation}</small>
      {result.synthetic && <p className="notice">This demonstration model was trained on synthetic data.</p>}
    </section>
  }
  if (scan.status === 'invalid' || scan.status === 'unavailable') {
    return <section className="waiting error">
      <span className="flag" aria-hidden="true">!</span>
      <h2>{scan.status === 'invalid' ? 'Check the address' : 'Checker unavailable'}</h2>
      <p id="check-error">{scan.message}</p>
    </section>
  }
  const busy = scan.status === 'pending'
  return <section className="waiting" aria-busy={busy}>
    <span className="scan-mark" aria-hidden="true" />
    <h2>{busy ? 'Analyzing address…' : 'Ready to check'}</h2>
    <p>{busy ? 'Reading the URL features.' : 'Enter a link and select Analyze URL to see the model estimate.'}</p>
  </section>
}
