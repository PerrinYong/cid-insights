import { afterEach, expect, it, vi } from 'vitest'

afterEach(() => { vi.unstubAllGlobals(); vi.unstubAllEnvs() })

it('shares concurrent requests, evicts old details and retries errors', async () => {
  vi.stubEnv('VITE_CID_API_BASE_URL', '')
  const { loadMacroReport, loadProject, loadProjectNames } = await import('./serving-client')
  const reads: string[] = []
  const fetch = vi.fn(async (url: string) => {
    if (url.endsWith('/current.json')) return Response.json({ data_version: 'data-local' })
    reads.push(url)
    if (url.endsWith('/macro-reports/first.json') && reads.filter(x => x === url).length === 1)
      return new Response(null, { status: 503 })
    if (url.endsWith('/references.json')) return Response.json({ projects: [{ project_id: 'a', project_name: 'A' }] })
    return Response.json({ url })
  })
  vi.stubGlobal('fetch', fetch)
  const [a, b] = await Promise.all([loadProject('p'), loadProject('p')])
  expect(a).toBe(b)
  expect(reads).toHaveLength(1)
  for (let n = 0; n < 6; n++) await loadProject('p' + n)
  expect(await loadProject('p')).not.toBe(a)
  await expect(loadMacroReport('first')).rejects.toThrow('503')
  await expect(loadMacroReport('first')).resolves.toBeDefined()
  const names = await loadProjectNames(['a'])
  expect(names.get('a')).toBe('A')
  expect(await loadProjectNames(['a'])).toBe(names)
})

it('fails closed on missing or mixed release data without a full-index fallback', async () => {
  vi.resetModules()
  vi.stubEnv('VITE_CID_API_BASE_URL', 'https://example.org')
  vi.stubGlobal('document', { documentElement: { dataset: { cidRelease: 'web-release-a', cidVersion: 'data-a' } } })
  const fetch = vi.fn(async (url: string) => url.includes('research-pages')
    ? Response.json({ release_id: 'web-release-b', data_version: 'data-a' })
    : new Response(null, { status: 404 }))
  vi.stubGlobal('fetch', fetch)
  const { loadProjectNames, loadTrendProjects, loadReportProjects, readPublicDocument } = await import('./serving-client')
  await expect(readPublicDocument('research-pages/matrices/users/1')).rejects.toThrow('Mixed releases')
  await expect(loadProjectNames(['project-one', 'project-one'])).rejects.toThrow()
  await expect(loadTrendProjects()).rejects.toThrow()
  await expect(loadReportProjects('macro-report-test')).rejects.toThrow()
  const urls = fetch.mock.calls.map(([url]) => url)
  expect(urls).toHaveLength(4)
  expect(urls[1]).toMatch(/projects\/names\?ids=project-one$/)
  expect(urls.every(url => url.includes('/web-release-a/') && !url.includes('references'))).toBe(true)
})

async function researchReader(release = 'web-release-a') {
  vi.resetModules()
  vi.stubEnv('VITE_CID_API_BASE_URL', 'https://example.org')
  vi.stubGlobal('document', { documentElement: { dataset: { cidRelease: release, cidVersion: 'data-a' } } })
  return (await import('./serving-client')).readPublicDocument
}

const indexPath = 'analytics/matrices/index'
const pagePath = 'research-pages/matrices/users/'
const example = {
  release_id: 'web-release-a', data_version: 'data-a', collection: 'users',
  page: 1, page_count: 5, items: [], example_names: {},
}

it('shares concurrent reads, keeps the four most recent pages and isolates a new release', async () => {
  const read = await researchReader()
  const fetch = vi.fn(async (url: string) => {
    const release_id = url.split('/web-releases/')[1].split('/')[0]
    return Response.json(url.endsWith('.json') ? { data_version: 'data-a', matrices: [] }
      : { ...example, release_id, page: Number(url.split('/').pop()) })
  })
  vi.stubGlobal('fetch', fetch)
  const [index, first, sameIndex, samePage] = await Promise.all([
    read(indexPath), read(pagePath + 1), read(indexPath), read(pagePath + 1),
  ])
  expect(index).toBe(sameIndex)
  expect(first).toBe(samePage)
  expect(fetch).toHaveBeenCalledTimes(2)
  const second = await read(pagePath + 2)
  await read(pagePath + 3)
  await read(pagePath + 4)
  expect(await read(pagePath + 1)).toBe(first)
  await read(pagePath + 5)
  expect(await read(pagePath + 1)).toBe(first)
  expect(await read(indexPath)).toBe(index)
  expect(fetch).toHaveBeenCalledTimes(6)
  expect(await read(pagePath + 2)).not.toBe(second)
  const next = await researchReader('web-release-b')
  expect(await next(indexPath)).not.toBe(index)
  expect(await next(pagePath + 1)).toMatchObject({ release_id: 'web-release-b' })
  expect(fetch.mock.calls.slice(-2).every(([url]) => url.includes('/web-release-b/'))).toBe(true)
})

it('evicts failed or inconsistent table responses before retrying the same URL', async () => {
  const read = await researchReader()
  const fetch = vi.fn()
    .mockResolvedValueOnce(Response.json({ data_version: 'wrong', matrices: [] }))
    .mockResolvedValueOnce(Response.json({ data_version: 'data-a', matrices: [] }))
    .mockResolvedValueOnce(new Response(null, { status: 503 }))
    .mockResolvedValueOnce(Response.json({ ...example, release_id: 'web-release-b' }))
    .mockResolvedValueOnce(Response.json({ ...example, page: 2 }))
    .mockResolvedValueOnce(Response.json(example))
  vi.stubGlobal('fetch', fetch)
  await expect(read(indexPath)).rejects.toThrow('Mixed releases')
  await expect(read(indexPath)).resolves.toMatchObject({ matrices: [] })
  await expect(read(pagePath + 1)).rejects.toThrow('503')
  await expect(read(pagePath + 1)).rejects.toThrow('Mixed releases')
  await expect(read(pagePath + 1)).rejects.toThrow('Incomplete research page')
  expect(await read(pagePath + 1)).toEqual(example)
  expect(fetch).toHaveBeenCalledTimes(6)
})
