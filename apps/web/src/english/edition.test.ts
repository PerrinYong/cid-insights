import type { MacroReport } from '@/types/serving'
import { describe, expect, it } from 'vitest'
import { edition } from './editions'
import { introduction } from './introductions'
import { catalogEn } from './catalog'
import { esc, external } from './html'
import { periodRange } from './resolve'
import { metadata, projectJumps } from '@/seo/pages'

describe('English edition', () => {
  it('drops outdated editorial copy instead of reusing it on current data', () => {
    expect(introduction('project-9a6f92e468e1a10a4a42', 'revised')).toBe('')
    expect(edition({ report_id: 'macro-report-26e58c4aad9d7b863620', generated_at: 'later' } as MacroReport)).toBeUndefined()
    expect(edition({ report_id: 'new', generated_at: 'now' } as MacroReport)).toBeUndefined()
  })
  it('pairs only indexable pages and uses locale-specific pagination', () => {
    const head = (query: Record<string, string>) => metadata('/projects', query, catalogEn['/projects'], 'https://example.org', true)
    expect(head({ page: '2' }).alternates.map(item => item.href)).toEqual([
      'https://example.org/projects?page=2', 'https://example.org/en/projects?page=2',
    ])
    expect(head({ q: 'music' }).alternates).toEqual([])
    expect(head({ q: 'music' }).robots).toContain('noindex')
  })
  it('keeps the time basis and page shortcuts unambiguous', () => {
    expect(periodRange(['2026-06', '2026-11'])).toBe('Jun–Nov 2026')
    expect(periodRange(['2025-W52', '2026-W01'])).toBe('W52 2025–W01 2026')
    expect(projectJumps(1, 21)).toEqual([10, 20])
    expect(projectJumps(1, 20)).toEqual([10])
    expect(projectJumps(2, 121)).toEqual([])
  })
  it('escapes markup and excludes non-web links', () => {
    expect(external('javascript:alert(1)', 'open')).toBe('')
    expect(esc('"><img onerror="1">')).toBe('&quot;&gt;&lt;img onerror=&quot;1&quot;&gt;')
  })
})
