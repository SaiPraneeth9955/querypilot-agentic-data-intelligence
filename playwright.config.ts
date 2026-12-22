import { defineConfig } from '@playwright/test'
import { resolve } from 'node:path'

const python = resolve(process.env.QP_PYTHON ?? (process.platform === 'win32' ? '.venv/Scripts/python.exe' : '.venv/bin/python'))
const live = process.env.QP_LIVE === '1'
const channel = process.env.QP_BROWSER as 'chrome' | 'msedge' | undefined
export default defineConfig({
  testDir: 'e2e',
  fullyParallel: false,
  workers: 1,
  use: { baseURL: 'http://127.0.0.1:4173', channel, screenshot: 'only-on-failure' },
  webServer: [
    { command: `"${python}" -m uvicorn querypilot.app:app --host 127.0.0.1 --port 8000`,
      url: 'http://127.0.0.1:8000/api/health',
      env: { QP_FIXTURE: live ? '0' : '1', QP_DATA: live ? '.qp-data/showcase' : '.qp-data/browser-tests' } },
    { command: live ? 'npm exec vite preview -- --port 4173' : 'npm run dev -- --port 4173',
      url: 'http://127.0.0.1:4173' },
  ],
})
