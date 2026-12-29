import { describe, expect, it } from 'vitest'

import { researchChartOption } from '@/charts/research-chart'
import type { ResearchChartDataset, ResearchChartSpec } from '@/data/serving'

function spec(overrides: Partial<ResearchChartSpec>): ResearchChartSpec {
  return {
    chart_id: 'chart-test',
    dataset_id: 'dataset-test',
    family: 'trend',
    variant: 'line_with_interval',
    question: '测试问题',
    title: '测试图表',
    subtitle: '测试口径',
    renderer: 'svg',
    zoom: false,
    drilldown: true,
    accessibility_summary: '测试可访问摘要',
    table_fallback: true,
    methodology: '测试方法',
    denominator_description: '测试分母',
    time_basis: 'upstream_added_at',
    provenance: {
      analytics_run_id: 'analytics-test',
      metric_versions: { 'metric-test': 2 },
      taxonomy_versions: ['2026.2'],
    },
    analytics_run_id: 'analytics-test',
    metric_ids: ['metric-test'],
    limitations: [],
    ...overrides,
  }
}

function dataset(rows: Array<Record<string, unknown>>): ResearchChartDataset {
  return {
    dataset_id: 'dataset-test',
    analytics_run_id: 'analytics-test',
    columns: Object.keys(rows[0] ?? {}),
    rows,
    metric_ids: ['metric-test'],
    generated_at: '2026-08-10T00:00:00Z',
  }
}

describe('research chart adapter', () => {
  it.each([false, true])('plots both published weekly counts without aggregating them (English: %s)', english => {
    const row = { period: '2026-W03', period_status: 'partial', total_project_count: 10,
      analyzed_project_count: 7, analysis_coverage: 0.7 }
    const data = dataset([row])
    const option = researchChartOption(spec({ variant: 'source_activity', zoom: true }), data, english)
    expect(option.dataset).toMatchObject({ source: [row] })
    expect(option.series).toMatchObject([
      { type: 'line', name: english ? 'New listings' : '新增收录项目', encode: { x: 'period', y: 'total_project_count' } },
      { type: 'line', name: english ? 'Analyzed' : '已完成分析', encode: { x: 'period', y: 'analyzed_project_count' } },
    ])
    expect(option.dataZoom).toContainEqual(expect.objectContaining({ type: 'slider' }))
    const tip = (option.tooltip as { formatter: (data: unknown) => string }).formatter([{ data: row }, { data: row }])
    expect(tip).toContain(english ? 'Incomplete' : '未结束周期')
    expect(tip).toContain(english ? 'Analyzed: 7' : '已分析项目数：7')
    expect(tip).not.toContain('total_project_count')
  })

  it('keeps source numbers and identities while formatting readable labels and tooltip values', () => {
    const data = dataset([{ category: 'productivity', share: 0.2055, count: 597 }])
    data.dataset_id = 'chart-dataset-snapshot-primary_domain'
    const option = researchChartOption(spec({ family: 'bar', x: { field: 'share', type: 'quantitative', unit: 'percent' } }), data)
    const tooltip = option.tooltip as { renderMode: string; formatter: (event: unknown) => string }
    expect(tooltip.renderMode).toBe('richText')
    expect(tooltip.formatter({ data: data.rows[0] })).toContain('类别：效率工具')
    expect(tooltip.formatter({ data: data.rows[0] })).toContain('占比：20.6%')
    expect(data.rows[0]).toEqual({ category: 'productivity', share: 0.2055, count: 597 })
    expect(option.animation).toBe(false)
  })
  it('renders program-provided confidence spans for trend charts', () => {
    const option = researchChartOption(
      spec({ family: 'trend', variant: 'line_with_interval' }),
      dataset([
        {
          period: '2026-07',
          category: 'ai_tools',
          share: 0.3,
          ci_low: 0.2,
          ci_high: 0.4,
          ci_span: 0.2,
          project_ids: ['project-a'],
        },
      ]),
    )

    const series = option.series as Array<Record<string, unknown>>
    expect(series).toHaveLength(3)
    expect(series[1]?.encode).toMatchObject({ y: 'ci_span' })
    expect(series[2]?.encode).toMatchObject({ y: 'share' })
  })

  it('renders interval marks and point estimates for forest charts', () => {
    const option = researchChartOption(
      spec({ family: 'forest', variant: 'effect_with_interval' }),
      dataset([
        {
          metric_id: 'metric-test',
          share_change_pp: 8,
          ci_low_pp: 2,
          ci_high_pp: 14,
          project_ids: ['project-a'],
        },
      ]),
    )

    const series = option.series as Array<Record<string, unknown>>
    expect(series[0]?.type).toBe('custom')
    expect(series[1]?.type).toBe('scatter')
  })
})
