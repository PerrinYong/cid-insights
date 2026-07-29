import { createServer } from 'node:http'
import { readFile, stat } from 'node:fs/promises'
import { extname, join, normalize, sep } from 'node:path'
import { fileURLToPath } from 'node:url'

import { chromium } from '@playwright/test'

const basePath = process.env.VITE_BASE_PATH?.trim()
if (!basePath || !basePath.startsWith('/') || !basePath.endsWith('/')) {
  throw new Error('VITE_BASE_PATH must start and end with "/" for Pages verification.')
}

const outputDirectory = fileURLToPath(new URL('../dist/', import.meta.url))
const indexHtml = await readFile(join(outputDirectory, 'index.html'), 'utf8')
const fallbackHtml = await readFile(join(outputDirectory, '404.html'), 'utf8')
await stat(join(outputDirectory, '.nojekyll'))

if (indexHtml !== fallbackHtml) {
  throw new Error('404.html must be an exact copy of index.html.')
}
if (!indexHtml.includes(`src="${basePath}assets/`)) {
  throw new Error(`Built HTML does not use the configured base path: ${basePath}`)
}
if (indexHtml.includes('src="/assets/')) {
  throw new Error('Built HTML contains a root-relative asset that breaks project Pages.')
}

const contentTypes = {
  '.css': 'text/css; charset=utf-8',
  '.html': 'text/html; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.map': 'application/json; charset=utf-8',
  '.txt': 'text/plain; charset=utf-8',
}

function artifactPath(requestPath) {
  if (!requestPath.startsWith(basePath)) return undefined
  const relativePath = decodeURIComponent(requestPath.slice(basePath.length))
  const normalizedPath = normalize(relativePath || 'index.html')
  if (normalizedPath.startsWith(`..${sep}`) || normalizedPath === '..') return undefined
  return join(outputDirectory, normalizedPath)
}

async function isFile(filePath) {
  try {
    return (await stat(filePath)).isFile()
  } catch {
    return false
  }
}

const server = createServer(async (request, response) => {
  const requestUrl = new URL(request.url ?? '/', 'http://127.0.0.1')
  const requestedArtifact = artifactPath(requestUrl.pathname)
  try {
    const filePath =
      requestedArtifact && (await isFile(requestedArtifact))
        ? requestedArtifact
        : join(outputDirectory, '404.html')
    const body = await readFile(filePath)
    response.writeHead(filePath === requestedArtifact ? 200 : 404, {
      'content-type': contentTypes[extname(filePath)] ?? 'application/octet-stream',
    })
    response.end(body)
  } catch (error) {
    response.writeHead(500, { 'content-type': 'text/plain; charset=utf-8' })
    response.end(error instanceof Error ? error.message : 'Unknown preview failure')
  }
})

await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve))
const address = server.address()
if (!address || typeof address === 'string') throw new Error('Preview server did not start.')

const origin = `http://127.0.0.1:${address.port}`
const browser = await chromium.launch()
try {
  const page = await browser.newPage()
  const response = await page.goto(`${origin}${basePath}projects`)
  if (response?.status() !== 404) {
    throw new Error('Deep-link verification must exercise the Pages 404 fallback.')
  }
  await page.getByRole('heading', { name: '从真实收录记录查找项目。' }).waitFor()
  await page.getByRole('link', { name: '趋势', exact: true }).click()
  await page
    .getByRole('heading', { name: '先准确描述收录变化，再解释产品趋势。' })
    .waitFor()
  if (!page.url().startsWith(`${origin}${basePath}trends`)) {
    throw new Error(`Client-side route escaped the configured base path: ${page.url()}`)
  }
} finally {
  await browser.close()
  await new Promise((resolve, reject) =>
    server.close((error) => (error ? reject(error) : resolve())),
  )
}

process.stdout.write(`Verified GitHub Pages base path and deep-link fallback: ${basePath}\n`)
