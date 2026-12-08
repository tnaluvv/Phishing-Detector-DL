export type Verdict = 'legitimate' | 'phishing' | 'inconclusive'

export interface CheckResult {
  normalized_url: string
  hostname: string
  verdict: Verdict
  model_name: string
  synthetic: boolean
  limitation: string
  reason: string | null
}

interface Metrics {
  f1: number
  precision: number
  recall: number
  accuracy: number
  n_records: number
}

interface Cohort {
  name: string
  overall: {
    n_records: number
    phishing: number
    legitimate: number
    true_positives: number
    false_positives: number
    false_negatives: number
    true_negatives: number
    inconclusive_phishing: number
    inconclusive_legitimate: number
    coverage: number
  }
  sources: {
    source: string
    label: 0 | 1
    n_records: number
    first_observed: string
    last_observed: string
  }[]
}

export interface ResearchReport {
  model_name: string
  synthetic: boolean
  split_counts: { train: number; validation: number; test: number }
  validation: Record<string, Metrics>
  test: (Metrics & { confusion_matrix: [[number, number], [number, number]]; unsupported_records: number }) | null
  notes: string[]
  cohorts: Cohort[]
  unavailable_cohorts: number
}

export class CheckError extends Error {
  readonly kind: 'invalid' | 'unavailable'

  constructor(kind: 'invalid' | 'unavailable', message: string) {
    super(message)
    this.kind = kind
  }
}

export async function checkUrl(url: string, signal: AbortSignal): Promise<CheckResult> {
  const response = await fetch('/api/v1/check', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ url }), signal, cache: 'no-store',
  })
  if (response.status === 422) {
    const error = await response.json().catch(() => null)
    throw new CheckError('invalid', typeof error?.detail === 'string'
      ? error.detail : 'Enter a complete web address beginning with http:// or https://.')
  }
  if (!response.ok) throw new CheckError('unavailable', 'The checker is unavailable. Please try again.')
  const result: CheckResult = await response.json()
  if (!['legitimate', 'phishing', 'inconclusive'].includes(result.verdict)
    || typeof result.normalized_url !== 'string' || typeof result.hostname !== 'string'
    || typeof result.limitation !== 'string' || typeof result.model_name !== 'string'
    || typeof result.synthetic !== 'boolean' || !(result.reason === null || typeof result.reason === 'string')) {
    throw new CheckError('unavailable', 'The checker returned an unreadable result. Please try again.')
  }
  return result
}

export async function getResearch(signal: AbortSignal): Promise<ResearchReport> {
  const response = await fetch('/api/v1/research', { signal, cache: 'no-store' })
  if (!response.ok) throw new Error('Research unavailable')
  const report: ResearchReport = await response.json()
  if (!Array.isArray(report.cohorts) || !report.split_counts || !report.validation) {
    throw new Error('Research unavailable')
  }
  return report
}

export function modelName(name: string) {
  const names: Record<string, string> = {
    random_forest: 'Random Forest', gradient_boosting: 'Gradient Boosting',
    logistic_regression: 'Logistic Regression', dummy: 'Majority baseline',
  }
  return names[name] ?? name
}
