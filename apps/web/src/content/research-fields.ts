import { chartColumnLabel, chartMetricText, chartValueText } from './chart-reading'
import { topicName } from './metric-labels'
import { labelDimensionValue } from '@/taxonomy/labels'

const labels: Record<string, string> = {
  sample_size: '样本数',
  period_id: '收录周期', end_period_id: '最后一个周期', period_ids: '包含的周期', start: '起始日期',
  end: '结束日期', status: '周期状态', grain: '统计频率', observed_days: '观察天数', total_days: '总天数',
  window_size: '合并的周期数', observation_ids: '观测记录数', value: '项目占比', coverage: '资料可确认的比例',
  baseline_period_ids: '对照期', recent_period_ids: '近期', baseline_count: '对照期项目数',
  recent_count: '近期项目数', baseline_denominator: '对照期样本数', recent_denominator: '近期样本数',
  baseline_share: '对照期占比', recent_share: '近期占比', recent_coverage: '近期资料可确认的比例',
  baseline_coverage: '对照期资料可确认的比例', relative_share_change: '占比的相对变化',
  absolute_count_change: '项目数增减', comparable: '是否可比', coverage_met: '资料完整程度达标',
  precision_met: '精度达标', material_effect: '变化幅度达标', confidence_level: '置信水平',
  difference_uncertainty: '占比差的置信区间', uncertainty: '占比的置信区间', low: '下限', high: '上限',
  method: '计算方法', estimator: '估计方式', model: '统计模型', coefficient: '模型系数',
  standard_error: '标准误', p_value: '显著性检验 p 值', q_value: '多重比较调整后的 q 值',
  direction: '变化方向', developer_normalized_direction: '按开发者平衡后的方向',
  source_adjusted_direction: '控制来源差异后的方向', source_adjusted_coefficient: '控制来源差异后的系数',
  source_adjusted_p_value: '控制来源差异后的 p 值', unadjusted_coefficient: '原始系数',
  unadjusted_p_value: '原始 p 值', robust_slope: '稳健斜率', robust_slope_high: '稳健斜率上限',
  robust_slope_low: '稳健斜率下限', confounding_warning: '其他因素可能影响结果',
  sensitivity_conflict: '不同方法的结果存在分歧', limitations: '解读限制',
  dimension: '分类依据', dimension_value: '具体类别', taxonomy_dimension: '分类依据', taxonomy_value: '具体类别',
  taxonomy_version: '分类版本', metric_version: '指标版本', period_grain: '统计频率', time_basis: '时间依据',
  entity_grain: '统计单位', weighting_policy: '计权单位', population_rule: '纳入范围',
  numerator_definition: '哪些项目计入此类', denominator_definition: '与哪些项目比较',
  denominator_policy: '样本范围', policy: '范围', matching_rule: '匹配方式', unknown_policy: '信息未知时',
  interpretation_boundary: '解读范围', represents: '可以说明', does_not_represent: '无法说明',
  multi_value_policy: '分类是否重叠', uncertainty_method: '区间估计方法', minimum_precision: '最低精度要求',
  maximum_interval_width_pp: '区间最大宽度（百分点）', minimum_denominator: '最少样本数',
  minimum_material_effect_pp: '最小变化幅度（百分点）',
}

const codes: Record<string, string> = {
  snapshot: '截至统计日', calendar_month: '按自然月', iso_week: '按周（周一至周日）', upstream_added_at: '名录收录日期',
  all_eligible_projects: '符合统计条件的全部项目', approved_project_insights: '已完成分析并通过审核的项目',
  project: '项目', proportion: '占比', project_has_dimension_value: '项目包含这项分类',
  multi_label: '同一项目可以属于多类', exclusive: '每个项目只归入一类', include_in_denominator: '仍计入样本总数',
  binomial_gee: '二项广义估计方程（GEE）', wilson: 'Wilson 区间', newcombe: 'Newcombe 区间',
  increasing: '上升', decreasing: '下降', stable: '平稳', insufficient: '证据不足',
}
const ratios = new Set(['coverage', 'analysis_coverage', 'repeat_developer_share', 'value', 'relative_share_change', 'confidence_level', 'baseline_share', 'recent_share',
  'recent_coverage', 'baseline_coverage', 'row_share', 'column_share', 'support', 'share', 'low', 'high'])
const internal = new Set(['analytics_run_id', 'comparison_id', 'rolling_window_id', 'series_id',
  'trend_id', 'project_ids', 'public_name', 'public_description'])

export function reportStatistic(path: string, value: string | number | boolean | null): string {
  const key = path.split('.').pop() ?? ''
  const label = labels[key] ?? chartColumnLabel(key)
  const name = label === key ? '统计值' : label
  if (typeof value === 'number' && ['q_value', 'p_value'].includes(key) && value > 0 && value < 0.001) {
    return name + ' ' + value.toExponential(2)
  }
  if (key === 'share_change_pp' && typeof value === 'number') {
    return '占比变化 ' + (value > 0 ? '+' : '') + chartValueText(key, value) + ' 个百分点'
  }
  return name + ' ' + fieldText(key, value, {})
}

export function directionText(direction: string): string {
  return codes[direction] ?? '方向未确定'
}

export function researchFields(item: Record<string, unknown>): [string, string][] {
  return Object.entries(item).filter(([key]) => !internal.has(key)).map(([key, value]) =>
    [labels[key] ?? chartColumnLabel(key), fieldText(key, value, item)])
}

function fieldText(key: string, value: unknown, item: Record<string, unknown>): string {
  if (value == null) return '暂无数据'
  if (typeof value === 'boolean') return value ? '是' : '否'
  if (key === 'source_board_project_counts') return chartValueText(key, value)
  if (Array.isArray(value)) return key === 'observation_ids' ? String(value.length) : value.join('、')
  if (key === 'difference_uncertainty' && typeof value === 'object') {
    return Object.entries(value).map(([field, bound]) => {
      const text = (field === 'low' || field === 'high') && typeof bound === 'number'
        ? chartValueText('share_change_pp', bound * 100) + ' 个百分点'
        : fieldText(field, bound, item)
      return (labels[field] ?? chartColumnLabel(field)) + '　' + text
    }).join('\n')
  }
  if (typeof value === 'object') return researchFields(value as Record<string, unknown>)
    .map(([name, text]) => name + '　' + text).join('\n')
  if (key === 'metric_id') return chartMetricText(String(value))
  if (key === 'dimension' || key === 'taxonomy_dimension') return topicName(String(value))
  if (key === 'dimension_value' || key === 'taxonomy_value') {
    return labelDimensionValue(String(item.dimension ?? item.taxonomy_dimension), String(value))
  }
  if (key === 'status') return chartValueText('period_status', value)
  if (typeof value === 'string') return codes[value] ?? chartValueText(key, value)
  if (ratios.has(key)) return chartValueText('share', value)
  if (typeof value === 'number' && !Number.isInteger(value) && !key.endsWith('_pp')) {
    return new Intl.NumberFormat('zh-CN', { maximumSignificantDigits: 6 }).format(value)
  }
  return chartValueText(key, value)
}
