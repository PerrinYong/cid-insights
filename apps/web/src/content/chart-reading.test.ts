import { reportStatistic, researchFields } from './research-fields'
import { describe, expect, it } from 'vitest'
import { chartCellText, chartColumnLabel, chartDisplayText, chartMetricText, chartReadingGuide, chartSourceRowIndex, chartValueText } from './chart-reading'

describe('chart reading presentation', () => {
  it('keeps report units, nonzero q values and evidence language intact', () => {
    expect(reportStatistic('recent_share', .3234)).toBe('近期占比 32.3%')
    expect(reportStatistic('cells.0.row_share', .25)).toContain('25%')
    expect(reportStatistic('share_change_pp', 16.111)).toBe('占比变化 +16.1 个百分点')
    expect(reportStatistic('q_value', 5.77e-9)).toContain('5.77e-9')
    expect(reportStatistic('comparable', false)).toBe('是否可比 否')
    expect(reportStatistic('source_adjusted_direction', 'increasing')).toContain('上升')
    expect(reportStatistic('recent_coverage', null)).toContain('暂无数据')
  })
  it('labels dimensions and categories without mutating their underlying identifiers', () => {
    expect(chartDisplayText('primary_domain__product_form')).toBe('项目领域 × 产品形态')
    expect(chartCellText('category', 'productivity', 'chart-dataset-snapshot-primary_domain')).toBe('效率工具')
    expect(chartCellText('x', 'merchants', 'chart-dataset-matrix-target_user__primary_jtbd')).toBe('商家')
    expect(chartCellText('category', 'automation', 'chart-dataset-calendar_month-capability')).toBe('自动化')
    expect(chartMetricText('calendar_month.capability.automation.share')).toBe('月度 · 核心功能：自动化占比')
    expect(chartMetricText('snapshot.pricing_model.每月 9.9 元.share')).toBe('当前 · 收费方式：每月 9.9 元占比')
    expect(chartCellText('category', 'free_trial', 'chart-dataset-snapshot-pricing_model')).toBe('免费试用')
    expect(chartValueText('source_board_project_counts', { general: 42 })).toBe('普通用户版 42 个')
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
  it('shows interval bounds in the same units as the differences they describe', () => {
    const fields = Object.fromEntries(researchFields({
      difference_uncertainty: { low: -0.11526, high: 0.06746, confidence_level: 0.95 },
      uncertainty: { low: 0.154 },
      analysis_coverage: 0.75,
    }))
    expect(fields['占比差的置信区间']).toContain('-11.5 个百分点')
    expect(fields['占比差的置信区间']).toContain('6.7 个百分点')
    expect(fields['占比差的置信区间']).toContain('95%')
    expect(fields['占比的置信区间']).toContain('15.4%')
    expect(fields['分析覆盖率']).toBe('75%')
  })
  it('explains the different meanings of count, proportion, difference and co-occurrence', () => {
    expect(chartReadingGuide({ family: 'bar', variant: 'sorted_horizontal_bar' })).toContain('未知信息仍计入分母')
    expect(chartReadingGuide({ family: 'trend', variant: 'source_activity' })).toContain('收录时间')
    expect(chartReadingGuide({ family: 'trend', variant: 'line_with_interval' })).toContain('来源选择偏差')
    expect(chartReadingGuide({ family: 'forest', variant: 'effect_with_interval' })).toContain('跨过 0')
    expect(chartReadingGuide({ family: 'matrix', variant: 'heatmap' })).toContain('关联不能证明因果')
  })
})
