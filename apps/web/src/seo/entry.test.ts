import { expect, it } from 'vitest'
import { entryLinks } from './entry'

const views = {
  Project: ['assets/Project.js', 'assets/project.css', '../private.js'],
  English: ['assets/english.js'],
}

it('matches pinned primary documents and only the requested locale', () => {
  const links = entryLinks('/projects/project-abc', {}, false, 'web-release-1', views)
  expect(links).toContain('as="fetch" crossorigin href="/api/v1/web-releases/web-release-1/documents/projects/project-abc.json"')
  expect(links).toContain('rel="modulepreload" crossorigin href="/assets/Project.js"')
  expect(links).toContain('as="style" crossorigin href="/assets/project.css"')
  expect(links).not.toMatch(/private|english/)
  expect(entryLinks('/projects/project-abc', {}, true, 'web-release-1', views)).toContain('english.js')
  expect(entryLinks('/admin/login', {}, false, 'web-release-1', views)).toBe('')
  expect(entryLinks('/reports', {}, false, '../invalid', views)).toBe('')
})

it('never hints unfiltered pages on a search or interpolates visitor text', () => {
  const search = entryLinks('/projects', { q: 'private query' }, false, 'web-release-1', views)
  expect(search).toContain('/projects/catalog')
  expect(search).not.toMatch(/pages|query/)
  expect(entryLinks('/projects', { page: '3' }, false, 'web-release-1', views)).toContain('projects/pages/003.json')
  expect(entryLinks('/analytics/trends', {}, false, 'web-release-1', views)).toContain('analytics/trends.json')
})

it('preloads only the requested English table projection on deep links', () => {
  const links = entryLinks('/analytics/relationships/users', { page: '2' }, true, 'web-release-1', views)
  expect(links).toContain('web-release-1/research-pages/matrices/users/2"')
  expect(links).not.toContain('references')
  expect(entryLinks('/analytics/research/chart-datasets/stack', {}, true, 'web-release-1', views))
    .toContain('/research-pages/chart-datasets/stack/1"')
})
