import { test, expect } from '@playwright/test'

const course = 'https://www.coursera.org/learn/cyber-threat-hunting'
const estimate = (url: string) => ({
  normalized_url: url, hostname: new URL(url).hostname, verdict: 'legitimate',
  model_name: 'random_forest', synthetic: false, reason: null, limitation: 'Test estimate.',
})

test.beforeEach(async ({ page }) => {
  await page.route('**/api/v1/research', route => route.fulfill({ status: 503, json: { detail: 'No report' } }))
})

test('a sample fills the form; Enter checks it, and navigation preserves the result', async ({ page }) => {
  const submissions: string[] = []
  await page.route('**/api/v1/check', async route => {
    expect(route.request().method()).toBe('POST')
    const url = route.request().postDataJSON().url
    submissions.push(url)
    await route.fulfill({ json: estimate(url) })
  })
  await page.setViewportSize({ width: 375, height: 740 })
  await page.goto('/')
  await page.getByRole('link', { name: 'Check a URL' }).click()
  const field = page.getByLabel('Website URL')
  await page.getByRole('button', { name: 'Course page' }).click()
  await expect(field).toHaveValue(course)
  expect(submissions).toEqual([])
  await field.press('Enter')
  await expect(page.getByRole('heading', { name: 'Likely legitimate' })).toBeVisible()
  expect(submissions).toEqual([course])
  await expect(page.getByText('www.coursera.org', { exact: true })).toBeVisible()
  await expect(page.locator('a[href*="coursera.org"]')).toHaveCount(0)
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy()
  await page.getByRole('navigation').getByRole('link', { name: 'Research' }).click()
  await page.goBack()
  await expect(page.getByRole('heading', { name: 'Likely legitimate' })).toBeVisible()
  await field.fill('https://example.test/learn')
  await expect(page.getByRole('heading', { name: 'Ready to check' })).toBeVisible()
})

test('a late response cannot replace the result for the new address', async ({ page }) => {
  const old = 'https://old.example.test'
  const next = 'https://new.example.test'
  let release!: () => void
  const pending = new Promise<void>(resolve => { release = resolve })
  let completed!: () => void
  const delivered = new Promise<void>(resolve => { completed = resolve })
  await page.route('**/api/v1/check', async route => {
    const url = route.request().postDataJSON().url
    if (url === old) await pending
    try { await route.fulfill({ json: estimate(url) }) }
    finally { if (url === old) completed() }
  })
  await page.goto('/checker')
  const field = page.getByLabel('Website URL')
  await field.fill(old)
  const first = page.waitForRequest(request => request.url().endsWith('/api/v1/check'))
  await field.press('Enter')
  await first
  await field.fill(next)
  await field.press('Enter')
  await expect(page.getByText('new.example.test', { exact: true })).toBeVisible()
  release()
  await delivered
  await expect(page.getByText('old.example.test', { exact: true })).toHaveCount(0)
  await expect(page.getByText('new.example.test', { exact: true })).toBeVisible()
})

test('validation and service errors are distinct and a retry can return an abstention', async ({ page }) => {
  let attempt = 0
  await page.route('**/api/v1/check', route => {
    const url = route.request().postDataJSON().url
    if (++attempt === 1) return route.fulfill({ status: 422, json: { detail: 'Enter an HTTP(S) address.' } })
    if (attempt === 2) return route.fulfill({ status: 503, json: { detail: 'No model' } })
    return route.fulfill({ json: { ...estimate(url), verdict: 'inconclusive', reason: 'Too few training examples.' } })
  })
  await page.goto('/checker')
  const field = page.getByLabel('Website URL')
  await field.fill('not a url')
  await field.press('Enter')
  await expect(page.getByRole('heading', { name: 'Check the address' })).toBeVisible()
  await field.fill('https://example.test/learn')
  await field.press('Enter')
  await expect(page.getByRole('heading', { name: 'Checker unavailable' })).toBeVisible()
  await page.getByRole('button', { name: 'Analyze URL' }).click()
  await expect(page.getByRole('heading', { name: 'Inconclusive' })).toBeVisible()
  await expect(page.getByText('Too few training examples.')).toBeVisible()
})
