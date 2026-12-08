import type { Evidence } from '../App'
import { modelName, type ResearchReport } from '../api/client'
import { count, Readout } from '../components/Readout'

const chapter = 'https://github.com/tnaluvv/phishing-website-detector/blob/3c028e8d8ec3dac056309f927338a12ec9c18e27/docs/results-and-discussion.md'
const percent = (value: number) => (value * 100).toFixed(1) + '%'

function Internal({ report }: { report: ResearchReport }) {
  const rows = Object.entries(report.validation).sort(([, a], [, b]) => b.f1 - a.f1)
  const matrix = report.test?.confusion_matrix
  return <>
    <section className="research-block">
      <h2>Model comparison</h2>
      <p>{modelName(report.model_name)} was selected by phishing F1. The run used {count(report.split_counts.train)} training URLs and {count(report.split_counts.validation)} validation URLs, with separate domains in each partition.</p>
      <div className="table-wrap" role="region" aria-label="Validation comparison" tabIndex={0}>
        <table><caption>Validation scores · phishing is the positive class</caption>
          <thead><tr><th scope="col">Model</th><th scope="col">F1</th><th scope="col">Precision</th><th scope="col">Recall</th><th scope="col">Accuracy</th></tr></thead>
          <tbody>{rows.map(([name, metrics]) => <tr key={name} className={name === report.model_name ? 'selected-model' : undefined}>
            <th scope="row">{modelName(name)}</th><td>{metrics.f1.toFixed(3)}</td><td>{metrics.precision.toFixed(3)}</td>
            <td>{metrics.recall.toFixed(3)}</td><td>{percent(metrics.accuracy)}</td></tr>)}</tbody>
        </table>
      </div>
    </section>
    <section className="research-block"><h2>Held-out test</h2>
      {report.test && matrix ? <>
        <p>The classifier achieved {percent(report.test.accuracy)} accuracy and a phishing F1 of {report.test.f1.toFixed(3)} on {count(report.test.n_records)} URLs.</p>
        <div className="readouts"><Readout value={matrix[1][1]} total={matrix[1][0] + matrix[1][1]} label="Phishing links detected" />
          <Readout value={matrix[0][1]} total={matrix[0][0] + matrix[0][1]} label="Legitimate links flagged" /></div>
        {report.test.unsupported_records > 0 && <p>The checker would give an inconclusive result for {count(report.test.unsupported_records)} of these test URLs.</p>}
      </> : <p>Verified held-out results are unavailable for this run.</p>}
      {report.notes.map((note, index) => <p key={index}>{note}</p>)}
    </section>
  </>
}

function External({ report }: { report: ResearchReport }) {
  return <section className="research-block"><h2>External evaluation</h2>
    {report.unavailable_cohorts > 0 && <p className="notice">{count(report.unavailable_cohorts)} external report(s) could not be verified for this model.</p>}
    {report.cohorts.length === 0 && <p>No verified external samples are available for this run.</p>}
    {report.cohorts.map(cohort => <article className="cohort" key={cohort.name}>
      <h3>{cohort.name === 'japan-2026-pilot' ? 'Japanese pilot' : cohort.name}</h3>
      <p>{count(cohort.overall.n_records)} URLs from independent sources. The model issued a verdict for {percent(cohort.overall.coverage)} of this sample.</p>
      <div className="readouts"><Readout value={cohort.overall.true_positives} total={cohort.overall.phishing} label="Phishing links detected" />
        <Readout value={cohort.overall.false_positives} total={cohort.overall.legitimate} label="Legitimate links flagged" /></div>
      <details><summary>Sample sources and observation dates</summary>
        <ul className="source-list">{cohort.sources.map((source, index) => <li key={index}>
          <strong>{source.source}</strong><span>{count(source.n_records)} {source.label ? 'phishing' : 'legitimate'} URLs · {source.first_observed}
            {source.first_observed !== source.last_observed && ' to ' + source.last_observed}</span></li>)}</ul>
      </details>
    </article>)}
    <p>These rates describe the sources and dates in each sample. Routine browsing can cover a different mix of sites.</p>
  </section>
}

export function Research({ evidence, retry }: { evidence: Evidence; retry: () => void }) {
  return <section className="page research">
    <header className="page-intro"><h1>Research</h1><p>How the model performs on phishing and legitimate URLs.</p></header>
    {evidence.status === 'ready' ? <>
      {evidence.report.synthetic && <p className="notice">This run uses synthetic demonstration data. The scores measure software behavior on those examples.</p>}
      <Internal report={evidence.report} /><External report={evidence.report} />
    </> : <div className="waiting" role="status">
      <h2>{evidence.status === 'loading' ? 'Loading results…' : 'Research results unavailable'}</h2>
      {evidence.status === 'unavailable' && <>
        <p>The report for the configured model could not be loaded.</p>
        <button className="text-link" type="button" onClick={retry}>Try again</button></>}
    </div>}
    <a className="text-link chapter" href={chapter} target="_blank" rel="noreferrer">Read the thesis results chapter <span aria-hidden="true">↗</span></a>
  </section>
}
