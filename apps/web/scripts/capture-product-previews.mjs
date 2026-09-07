import { createHash } from 'node:crypto'
import { mkdir, readFile, writeFile } from 'node:fs/promises'
import path from 'node:path'
import { setTimeout as delay } from 'node:timers/promises'
import { fileURLToPath } from 'node:url'

import { chromium } from '@playwright/test'
import { preview } from 'vite'

const scriptDirectory = path.dirname(fileURLToPath(import.meta.url))
const webRoot = path.resolve(scriptDirectory, '..')
const repositoryRoot = path.resolve(webRoot, '..', '..')
const publicDataRoot = path.join(webRoot, 'public', 'data')
const outputDirectory = path.join(
  repositoryRoot,
  'docs',
  'assets',
  'product-preview',
)
const host = '127.0.0.1'

async function readPublishedJson(relativePath) {
  const pointer = JSON.parse(
    await readFile(path.join(publicDataRoot, 'current.json'), 'utf8'),
  )
  return JSON.parse(
    await readFile(
      path.join(publicDataRoot, pointer.data_version, relativePath),
      'utf8',
    ),
  )
}

async function waitForStablePage(page, baseUrl, route, readySelector) {
  await page.goto(`${baseUrl}${route}`, { waitUntil: 'networkidle' })
  await page.locator(readySelector).first().waitFor({ state: 'visible' })
  await page.evaluate(async () => {
    await document.fonts.ready
  })
}

async function capture(page, fileName) {
  const screenshot = await page.screenshot({
    animations: 'disabled',
  })
  const outputPath = path.join(outputDirectory, fileName)

  // Windows preview/indexing processes can briefly hold an existing PNG open.
  // The screenshot is already captured, so retry only the bounded file write.
  for (let attempt = 1; attempt <= 5; attempt += 1) {
    try {
      await writeFile(outputPath, screenshot)
      return
    } catch (error) {
      const retryableCodes = new Set(['EACCES', 'EBUSY', 'EPERM', 'UNKNOWN'])
      if (attempt === 5 || !retryableCodes.has(error?.code)) throw error
      await delay(100 * 2 ** (attempt - 1))
    }
  }
}

async function describePreviewFile(fileName) {
  const content = await readFile(path.join(outputDirectory, fileName))
  return {
    file_name: fileName,
    byte_count: content.byteLength,
    sha256: createHash('sha256').update(content).digest('hex'),
  }
}

const overview = await readPublishedJson('overview.json')
const analysisHealth = await readPublishedJson('analysis-health.json')
let previewProject = overview.highlighted_analyses?.find(
  (project) => project.analysis_status === 'approved',
)
for (const run of analysisHealth.recent_runs ?? []) {
  if (previewProject) break
  const detail = await readPublishedJson(`projects/${run.project_id}.json`)
  if (detail.project.analysis_status !== 'approved') continue
  previewProject = {
    project_id: detail.project.project_id,
    project_name: detail.project.project_name,
    analysis_status: detail.project.analysis_status,
    analysis_agent: detail.project.analysis_run?.agent,
    analysis_model: detail.project.analysis_run?.model,
  }
}

if (!previewProject) {
  throw new Error(
    'Cannot capture the project detail preview without an approved project analysis.',
  )
}

await mkdir(outputDirectory, { recursive: true })

const previewServer = await preview({
  root: webRoot,
  logLevel: 'error',
  preview: {
    host,
    // Port 0 delegates allocation to the OS. Preview generation is an
    // isolated build step and must not fail because a developer already has
    // Vite, Playwright, or another local service listening on the default port.
    port: 0,
    strictPort: true,
  },
})
const previewAddress = previewServer.httpServer.address()
if (!previewAddress || typeof previewAddress === 'string') {
  throw new Error('Cannot determine the local preview server port.')
}
const baseUrl = `http://${host}:${previewAddress.port}`
const browser = await chromium.launch()

try {
  const page = await browser.newPage({
    viewport: { width: 1440, height: 900 },
    deviceScaleFactor: 1,
    locale: 'zh-CN',
    timezoneId: 'Asia/Shanghai',
  })
  await page.emulateMedia({ reducedMotion: 'reduce' })

  await waitForStablePage(page, baseUrl, '/', '.snapshot-card')
  await capture(page, 'overview.png')

  await waitForStablePage(
    page,
    baseUrl,
    '/projects?analysis=approved',
    '.explorer__summary',
  )
  await capture(page, 'projects.png')

  await waitForStablePage(
    page,
    baseUrl,
    `/projects/${encodeURIComponent(previewProject.project_id)}`,
    '.project-hero',
  )
  await capture(page, 'project-detail.png')
} finally {
  await browser.close()
  await new Promise((resolve, reject) => {
    previewServer.httpServer.close((error) => {
      if (error) reject(error)
      else resolve()
    })
  })
}

const previewFiles = await Promise.all(
  ['overview.png', 'projects.png', 'project-detail.png'].map(describePreviewFile),
)
await writeFile(
  path.join(outputDirectory, 'manifest.json'),
  `${JSON.stringify(
    {
      schema_version: '1.0',
      data_version: overview.meta.data_version,
      source_revision: overview.meta.source_revision,
      data_generated_at: overview.meta.generated_at,
      viewport: {
        width: 1440,
        height: 900,
        device_scale_factor: 1,
      },
      preview_project: {
        project_id: previewProject.project_id,
        project_name: previewProject.project_name,
        analysis_agent: previewProject.analysis_agent,
        analysis_model: previewProject.analysis_model,
      },
      files: previewFiles,
    },
    null,
    2,
  )}\n`,
  'utf8',
)

console.log(
  `Captured product previews from ${overview.meta.data_version} using ${previewProject.project_name}.`,
)
