import { describe, expect, it } from 'vitest'
import { readFileSync } from 'node:fs'
import { projectQuery, proportion, snapshot, minimumMatrixCount } from './research-links'
import { comparisonIds } from './compare'
import { mentionExcerpt, mentionFilter } from './mention'
import { conflictingAxes, grouped } from './groups'
import type { ServingProject } from '@/types/serving'

describe('research directory links', () => {
  const cell = { x_value: 'content_creators', y_value: 'generate_content', count: 25 }
  const id = 'target_user__primary_jtbd'
  const params = { user: cell.x_value, jtbd: cell.y_value, analysis: 'approved' }
  it('reproduces the two axes exactly and preserves the publication threshold', () => {
    const policy = JSON.parse(readFileSync('../../config/quality/defaults.json', 'utf8'))
    expect(minimumMatrixCount).toBe(policy.trend_guardrails.minimum_projects_per_cell)
    expect(projectQuery(id, cell)).toEqual(params)
    expect(projectQuery('chart-dataset-matrix-' + id, { x: cell.x_value, y: cell.y_value, count: cell.count })).toEqual(params)
    expect(projectQuery('chart-dataset-snapshot-target_user', { category: cell.x_value, count: 20 }))
      .toEqual({ user: cell.x_value, analysis: 'approved' })
  })
  it('never discards an unrecognized condition or supplies a missing denominator', () => {
    for (const field of [{ suppressed: true }, { count: 1 }, { x_value: 'unknown' }, { y_value: 'free' },
      { period: '2018-01' }, { eligible_for_insight: false }, { count: null }, { count: NaN }])
      expect(projectQuery(id, { ...cell, ...field })).toBeUndefined()
    for (const dimension of ['technical_layer', 'pricing_model', 'constructor'])
      expect(projectQuery('chart-dataset-snapshot-' + dimension, { category: '免费试用', count: 6 })).toBeUndefined()
    expect(proportion({ ...cell, row_share: 0.25 }, 'row')).toBeUndefined()
    expect(proportion({ ...cell, row_denominator: 100, row_share: 0.25 }, 'row')).toBe('25 / 100 (25.0%)')
    expect(snapshot('chart-dataset-snapshot-technology', { category: 'react', denominator: 100, count: 10, share: 0.4 })).toBeUndefined()
  })
  it('restricts comparison IDs and counts overlapping forms once', () => {
    const ids = [1,2,3,4].map(i => 'project-' + String(i).repeat(20))
    expect(conflictingAxes({ left: 'domain:media_processing', domain: 'productivity' })).toBe(true)
    expect(conflictingAxes({ right: 'form:web', domain: 'productivity' })).toBe(false)
    expect(comparisonIds(['../admin', ids[0], ids[0], 'bad', ...ids].join(','))).toEqual(ids.slice(0, 3))
    const rows = [['web', 'desktop'], ['web'], ['desktop'], []].map(product_forms => ({ product_forms }) as ServingProject)
    expect(grouped(rows, { left: 'form:web', right: 'form:desktop', group: 'left' }))
      .toEqual({ groups: { both: 1, left: 1, right: 1, neither: 1 }, rows: [rows[1]] })
  })
  it('highlights a literal mention with name precedence and bounded original text', () => {
    const row = { project_name: 'SRTP', one_sentence: '字'.repeat(100) + 'sRt字幕[0].*' } as ServingProject
    expect(mentionExcerpt(row, 'SRT')).toEqual({ name: false, before: '…' + '字'.repeat(24), hit: 'sRt', after: '字幕[0].*' })
    expect(mentionExcerpt(row, 'srtp')?.name).toBe(true)
    expect(mentionFilter('字幕[0].*')(row)).toBe(true)
    expect(mentionFilter('SRTP 字')(row)).toBe(false)
    expect(mentionFilter('RT')(row)).toBe(false)
  })
})
