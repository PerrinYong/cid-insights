import { describe, expect, it } from 'vitest'

import { catalog, metadata, missing, unavailable } from './pages'
import { render, resolvePage, type ReadDocument } from './render'

const origin = 'https://example.org'
const shell = '<html lang="zh-CN"><title>old</title><meta name="robots" content="old">' +
  '<div id="app"></div><script type="module" src="/app.js"></script></html>'

function documents(data: Record<string, unknown>): ReadDocument {
  return async <T>(name: string) => (data[name] as T | undefined) ?? null
}

describe('public document responses', () => {
  it('keeps tracking off canonical URLs and filters out of the index', () => {
    const head = (query: Record<string, string>) => metadata('/projects', query, catalog['/projects']!, origin)
    expect(head({ page: '1', utm_source: 'test' }).canonical).toBe(origin + '/projects')
    expect(head({ page: '2', sort: 'collected_desc' }).canonical).toBe(origin + '/projects?page=2')
    expect(head({ q: 'a' }).robots).toBe('noindex,follow')
    expect(head({ domain: 'media' }).canonical).toBe('')
  })

  it('renders escaped project facts and avoids unsafe external links', async () => {
    const path = '/projects/project-demo'
    const read = documents({
      'projects/project-demo': { project: {
        project_id: 'project-demo', project_name: '<img onerror="bad">',
        primary_url: 'javascript:alert(1)', developer_name: 'A & B', status: 'closed',
        analysis_status: 'approved', latest_analysis: { editorial: { one_sentence: 'A < B' } },
      } },
    })
    const { html, status } = render(shell, path, {}, origin, await resolvePage(path, {}, read))
    expect(status).toBe(200)
    expect(html).toContain('已关闭项目回顾')
    expect(html).toContain('A &amp; B')
    expect(html).toContain('A &lt; B')
    expect(html).not.toMatch(/<img|javascript:/)
  })

  it('distinguishes an unknown ID from an incomplete published project', async () => {
    const path = '/projects/project-demo'
    const refs = (projects: unknown[]) => documents({ 'project-reference/project-demo': { projects } })
    expect((await resolvePage(path, {}, refs([]))).page).toBe(missing)
    await expect(resolvePage(path, {}, refs([{ project_id: 'project-demo' }]))).rejects.toThrow()
    for (const page of [missing, unavailable]) {
      const { status, html } = render(shell, path, {}, origin, { page, body: '' })
      expect(status).toBe(page === missing ? 404 : 503)
      expect(html).toContain('noindex')
      expect(html).not.toContain('rel="canonical"')
      expect(html).not.toContain('type="module"')
    }
  })
})
