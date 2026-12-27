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
  const names = await loadProjectNames()
  expect(names.get('a')).toBe('A')
  expect(await loadProjectNames()).toBe(names)
})
