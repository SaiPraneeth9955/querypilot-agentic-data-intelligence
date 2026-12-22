import { mkdir, writeFile } from 'node:fs/promises'
import { test, expect } from '@playwright/test'

test('capture live local inference and workbench evidence', async ({ browser }, info) => {
  test.skip(process.env.QP_LIVE !== '1', 'Optional live showcase')
  test.setTimeout(160_000)
  const out = 'docs/media'
  await mkdir(out, { recursive: true })
  const context = await browser.newContext({
    baseURL: 'http://127.0.0.1:4173',
    viewport: { width: 1440, height: 900 },
    reducedMotion: 'reduce',
    recordVideo: { dir: info.outputPath('video'), size: { width: 1440, height: 900 } },
  })
  const page = await context.newPage()
  const video = page.video()
  let captured = false
  try {
    await page.goto('/')
    await expect(page.getByText('Ollama connected')).toBeVisible({ timeout: 15_000 })
    await page.locator('button.example').click()
    await page.getByRole('button', { name: 'Run investigation' }).click()
    await expect(page.getByRole('region', { name: 'Query result rows' })).toBeVisible({ timeout: 85_000 })
    await page.screenshot({ path: out + '/studio.png', fullPage: true })
    await page.waitForTimeout(1400)
    await page.getByRole('button', { name: 'Query inspector' }).click()
    await page.getByText(/Retrieved schema ·/).click()
    await page.screenshot({ path: out + '/inspector.png', fullPage: true })
    await page.waitForTimeout(1800)
    await page.getByRole('button', { name: 'New investigation' }).click()
    await page.getByRole('textbox', { name: 'Ask a question' }).fill('Delete cancelled orders')
    await page.getByRole('button', { name: 'Run investigation' }).click()
    await expect(page.getByText('reject', { exact: true })).toBeVisible({ timeout: 80_000 })
    await page.waitForTimeout(1500)
    await page.getByRole('button', { name: 'Evaluation Lab' }).click()
    await expect(page.getByRole('heading', { name: 'Policy comparison' })).toBeVisible()
    await page.screenshot({ path: out + '/evaluation.png', fullPage: true })
    await page.waitForTimeout(2200)
    const timing = await page.evaluate(() => {
      const entry = performance.getEntriesByType('navigation')[0] as PerformanceNavigationTiming
      return { browser: navigator.userAgent, domContentLoadedMs: entry.domContentLoadedEventEnd,
        loadEventMs: entry.loadEventEnd, transferBytes: entry.transferSize }
    })
    await writeFile(out + '/navigation.json', JSON.stringify(timing, null, 2) + '\n')
    captured = true
  } finally {
    await context.close()
    if (video && captured) await video.saveAs(out + '/querypilot-demo.webm')
  }
  const mobile = await browser.newPage({ baseURL: 'http://127.0.0.1:4173', viewport: { width: 390, height: 844 } })
  try {
    await mobile.goto('/')
    await expect(mobile.locator('button.example')).toBeVisible()
    await mobile.screenshot({ path: out + '/mobile.png', fullPage: true })
  } finally {
    await mobile.close()
  }
})
