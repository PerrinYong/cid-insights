import { defineConfig, devices } from '@playwright/test'

const previewPort = Number(process.env.CID_WEB_PREVIEW_PORT ?? 43_173)
if (!Number.isInteger(previewPort) || previewPort < 1 || previewPort > 65_535) {
  throw new Error('CID_WEB_PREVIEW_PORT must be an integer between 1 and 65535.')
}
const previewUrl = `http://127.0.0.1:${previewPort}`
const deployedUrl = process.env.CID_WEB_BASE_URL?.trim()
if (deployedUrl) {
  const parsedUrl = new URL(deployedUrl)
  if (!['http:', 'https:'].includes(parsedUrl.protocol)) {
    throw new Error('CID_WEB_BASE_URL must be an absolute HTTP(S) URL.')
  }
}
const baseUrl = deployedUrl?.replace(/\/$/, '') ?? previewUrl
const originIp = process.env.CID_WEB_ORIGIN_IP?.trim()
if (originIp && !deployedUrl) {
  throw new Error('CID_WEB_ORIGIN_IP is only valid with CID_WEB_BASE_URL.')
}
const originHostname = deployedUrl ? new URL(deployedUrl).hostname : undefined
const chromiumArgs =
  originIp && originHostname
    ? [
        '--proxy-server=direct://',
        `--proxy-bypass-list=${originHostname}`,
        `--host-resolver-rules=MAP ${originHostname} ${originIp},EXCLUDE localhost`,
      ]
    : []

export default defineConfig({
  testDir: './e2e',
  fullyParallel: true,
  forbidOnly: Boolean(process.env.CI),
  retries: process.env.CI ? 2 : 0,
  reporter: process.env.CI ? 'github' : 'list',
  use: {
    baseURL: baseUrl,
    trace: 'retain-on-failure',
  },
  webServer: deployedUrl
    ? undefined
    : {
        command: `npm run preview -- --host 127.0.0.1 --port ${previewPort}`,
        url: previewUrl,
        reuseExistingServer: !process.env.CI,
        timeout: 30_000,
      },
  projects: [
    {
      name: 'chromium',
      use: { ...devices['Desktop Chrome'], launchOptions: { args: chromiumArgs } },
    },
    {
      name: 'mobile-chromium',
      use: { ...devices['Pixel 7'], launchOptions: { args: chromiumArgs } },
    },
  ],
})
