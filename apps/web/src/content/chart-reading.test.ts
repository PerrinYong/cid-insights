import { describe, expect, it } from 'vitest'
import { chartCellText, chartColumnLabel, chartDisplayText, chartMetricText, chartReadingGuide, chartSourceRowIndex, chartValueText } from './chart-reading'

describe('chart reading presentation', () => {
  it('labels dimensions and categories without mutating their underlying identifiers', () => {
    expect(chartDisplayText('primary_domain__product_form')).toBe('主领域 × 产品形态')
    expect(chartCellText('category', 'productivity', 'chart-dataset-snapshot-primary_domain')).toBe('效率工具')
    expect(chartCellText('x', 'merchants', 'chart-dataset-matrix-target_user__primary_jtbd')).toBe('商家')
    expect(chartCellText('category', 'automation', 'chart-dataset-calendar_month-capability')).toBe('自动化')
    expect(chartMetricText('calendar_month.capability.automation.share')).toBe('月度 · 核心能力：自动化占比')
    expect(chartMetricText('future-metric')).toBe('future-metric')
  })
  it('resolves filtered-series and matrix drilldowns to original rows, never a series-local index', () => {
    const rows = [{ category: 'a', count: 1 }, { category: 'b', count: 2 }]
    expect(chartSourceRowIndex(rows, rows[1])).toBe(1)
    expect(chartSourceRowIndex(rows, { ...rows[1] })).toBe(1)
    expect(chartSourceRowIndex(rows, [0, 0, 2, rows[1]])).toBe(1)
    expect(chartSourceRowIndex(rows, undefined)).toBe(-1)
    expect(chartSourceRowIndex(rows, { category: 'missing' })).toBe(-1)
  })
  it('distinguishes ratios from percentage points and keeps unknown values unknown', () => {
    expect(chartValueText('share', 0.323374)).toBe('32.3%')
    expect(chartValueText('share_change_pp', 16.111)).toBe('16.1')
    expect(chartValueText('count', 2905)).toBe('2,905')
    expect(chartValueText('share', null)).toBe('—')
    expect(chartValueText('share', 0)).toBe('0%')
    expect(chartValueText('share', Number.NaN)).toBe('—')
  })
  it('uses explicit field and state labels without guessing unknown contract fields', () => {
    expect(chartColumnLabel('coverage')).toBe('字段已知率')
    expect(chartColumnLabel('analysis_coverage')).toBe('分析覆盖率')
    expect(chartValueText('period_status', 'partial')).toBe('未结束周期')
    expect(chartValueText('evidence_grade', 'watch')).toBe('观察信号')
    expect(chartColumnLabel('future_field')).toBe('future_field')
  })
  it('explains the different meanings of count, proportion, difference and co-occurrence', () => {
    expect(chartReadingGuide({ family: 'bar', variant: 'sorted_horizontal_bar' })).toContain('未知信息仍计入分母')
    expect(chartReadingGuide({ family: 'trend', variant: 'source_activity' })).toContain('收录时间')
    expect(chartReadingGuide({ family: 'trend', variant: 'line_with_interval' })).toContain('来源选择偏差')
    expect(chartReadingGuide({ family: 'forest', variant: 'effect_with_interval' })).toContain('跨过 0')
    expect(chartReadingGuide({ family: 'matrix', variant: 'heatmap' })).toContain('关联不能证明因果')
  })
})
