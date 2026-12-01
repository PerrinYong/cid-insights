import type { ResearchChartSpec } from '@/data/serving'
import { labelDimension, labelDimensionValue } from '@/taxonomy/labels'

export function chartDisplayText(text: string): string {
  return text.replaceAll('__', ' × ').replace(/\b[a-z][a-z_]*\b/g, (word) => {
    if (word === 'unknown') return '未知信息'
    if (word === 'lift') return '共现倍数'
    return labelDimension(word)
  })
}

export function chartCategoryText(value: string, dimension: string): string {
  return value === 'unknown' ? '公开资料未能确认' : labelDimensionValue(dimension, value)
}

export function chartMetricText(value: string): string {
  const parts = value.split('.')
  if (parts.length !== 4 || parts[3] !== 'share') return value
  const grains: Record<string, string> = { snapshot: '当前', calendar_month: '月度', iso_week: '周度' }
  const grain = grains[parts[0] ?? '']
  if (!grain) return value
  return `${grain} · ${labelDimension(parts[1]!)}：${chartCategoryText(parts[2]!, parts[1]!)}占比`
}

export function chartCellText(column: string, value: unknown, datasetId: string): string {
  if (typeof value === 'string') {
    if (column === 'metric_id') return chartMetricText(value)
    const matrix = datasetId.match(/^chart-dataset-matrix-(.+)__(.+)$/)
    if (matrix && (column === 'x' || column === 'y')) return chartCategoryText(value, matrix[column === 'x' ? 1 : 2]!)
    const snapshot = datasetId.match(/^chart-dataset-snapshot-(.+)$/)
    if (snapshot && column === 'category') return chartCategoryText(value, snapshot[1]!)
    const series = datasetId.match(/^chart-dataset-(?:calendar_month|iso_week)-(.+)$/)
    if (series && column === 'category') return chartCategoryText(value, series[1]!)
  }
  return chartValueText(column, value)
}

// A filtered ECharts series has its own dataIndex, not the original dataset row index.
export function chartSourceRowIndex(rows: Array<Record<string, unknown>>, eventData: unknown): number {
  const data = Array.isArray(eventData) ? eventData[3] : eventData
  if (!data || typeof data !== 'object' || Array.isArray(data)) return -1
  return rows.findIndex((row) => row === data || JSON.stringify(row) === JSON.stringify(data))
}

const columnLabels: Record<string, string> = {
  category: '类别', count: '项目数', denominator: '样本总数', share: '占比',
  ci_low: '占比区间下限', ci_high: '占比区间上限', ci_span: '占比区间宽度',
  coverage: '字段已知率', unknown_count: '信息未知项目数',
  period: '收录周期', period_status: '周期状态',
  total_project_count: '收录项目数', analyzed_project_count: '已分析项目数',
  analysis_coverage: '分析覆盖率', developer_count: '开发者数',
  repeat_developer_count: '重复出现的开发者数', repeat_developer_share: '重复开发者占比',
  source_board_project_counts: '各来源板面项目数', project_ids: '对应项目',
  metric_id: '指标', comparison_id: '比较编号',
  share_change_pp: '占比变化（百分点）', ci_low_pp: '变化区间下限（百分点）',
  ci_high_pp: '变化区间上限（百分点）', evidence_grade: '证据等级',
  x: '横轴类别', y: '纵轴类别', row_share: '该横轴类别内占比',
  column_share: '该纵轴类别内占比', support: '全样本共现占比', lift: '共现倍数',
}

const ratioColumns = new Set([
  'share', 'ci_low', 'ci_high', 'ci_span', 'coverage', 'analysis_coverage',
  'repeat_developer_share', 'row_share', 'column_share', 'support',
])
const states: Record<string, string> = {
  closed: '完整周期', partial: '未结束周期', undated: '日期未知',
  strong: '强证据', moderate: '中等证据', watch: '观察信号', insufficient: '证据不足',
}

export function chartColumnLabel(column: string): string {
  return columnLabels[column] ?? column
}

export function chartValueText(column: string, value: unknown): string {
  if (value == null) return '—'
  if (typeof value === 'number') {
    if (!Number.isFinite(value)) return '—'
    if (ratioColumns.has(column)) {
      return new Intl.NumberFormat('zh-CN', { style: 'percent', maximumFractionDigits: 1 }).format(value)
    }
    return new Intl.NumberFormat('zh-CN', { maximumFractionDigits: column.endsWith('_pp') ? 1 : 3 }).format(value)
  }
  if ((column === 'period_status' || column === 'evidence_grade') && typeof value === 'string') {
    return states[value] ?? value
  }
  return typeof value === 'object' ? JSON.stringify(value) : String(value)
}

export function chartReadingGuide(spec: Pick<ResearchChartSpec, 'family' | 'variant'>): string {
  if (spec.family === 'bar') return '条形越长，这类项目在已分析样本中的占比越高。多标签可以重叠；未知信息仍计入分母，未画出未知类别不等于没有未知。'
  if (spec.variant === 'source_activity') return '横轴是上游收录时间，纵轴是当期项目数。收录峰值可能来自集中补录；它不等于产品在那时发布，也不代表用户增长。'
  if (spec.family === 'trend') return '线表示每个收录周期内的类别占比，阴影表示程序计算的 95% 置信区间。先看样本量和未知信息，再看持续方向；模型区间不能消除来源选择偏差。'
  if (spec.family === 'forest' || spec.family === 'comparison') return '点表示两期占比相差多少个百分点，横线表示差值的 95% 置信区间。右侧是增加、左侧是减少；区间跨过 0 时，该次差异方向仍不确定。'
  if (spec.family === 'matrix') return '一个格子对应同时具有两类特征的项目，颜色深浅表示项目数。共现倍数大于 1 表示比独立假设下更常一起出现；请同时看数量，关联不能证明因果。'
  return '先确认样本、时间和分母，再阅读数值；可展开数据表核对图形中的具体结果。'
}
