import { expect, test } from '@playwright/test'

test('figures fetched after the first paint reveal on scroll and remain readable with reduced motion', async ({ page }) => {
  let release!: () => void
  const delayed = new Promise<void>(resolve => { release = resolve })
  await page.route('**/api/v1/research', async route => {
    await delayed
    await route.fulfill({ json: { synthetic: false, model_name: 'random_forest', split_counts: {}, validation: {},
      cohorts: [{ name: 'japan-2026-pilot', overall: {
        n_records: 20, legitimate: 12, phishing: 8, true_positives: 6, false_positives: 1,
      } }] } })
  })
  await page.setViewportSize({ width: 1280, height: 800 })
  await page.goto('/')
  await expect(page.getByText('Loading the evaluation report…')).toBeAttached()
  release()
  await expect(page.getByRole('heading', { name: 'Japanese pilot results' })).toBeAttached()
  const number = page.locator('.pilot-figures dd > span').first()
  const displacement = () => number.evaluate(node => new DOMMatrix(getComputedStyle(node).transform).m42)
  await expect.poll(displacement, { timeout: 3000 }).toBeGreaterThan(10)
  await page.locator('.pilot-figures').evaluate(node => node.scrollIntoView({ block: 'center' }))
  await expect.poll(displacement).toBe(0)
  await page.evaluate(() => window.scrollTo(0, 0))
  await expect.poll(displacement).toBeGreaterThan(10)
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await expect.poll(displacement).toBe(0)
})
