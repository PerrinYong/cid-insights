import { labelDimension, labelDimensionValue } from '@/taxonomy/labels'

// Identifier → business concept → question. Keys stay in API payloads, filters and CSV.
const topics: Record<string, [string, string]> = {
  primary_domain: ['项目领域', '这些项目主要解决哪些领域的问题？'],
  primary_jtbd: ['用户任务', '用户想用这些产品完成什么事？'],
  target_user: ['目标用户', '这些产品主要为谁设计？'],
  human_need: ['用户需求', '人们为什么需要这些产品？'],
  product_form: ['产品形态', '用户通过什么形式使用产品？'],
  capability: ['核心功能', '哪些功能最常见？'],
  ai_role: ['AI 的作用', 'AI 在产品中承担什么工作？'],
  delivery_mode: ['运行方式', '产品在本机运行，还是依赖云端？'],
  technology: ['已确认的技术', '公开资料能确认项目使用了哪些技术？'],
  technical_domain: ['技术领域', '开发者在解决哪些技术问题？'],
  technical_layer: ['技术层级', '技术工作集中在系统的哪些部分？'],
  pricing_model: ['收费方式', '项目公开了哪些收费方式？'],
  monetization_status: ['商业化进展', '哪些项目已公开商业化信息？'],
  open_source: ['开源情况', '有多少项目公开了源代码？'],
  source_board: ['收录板块', '这些项目来自名录的哪些板块？'],
  status: ['项目状态', '名录中的项目处于什么状态？'],
}

export function topicName(key: string): string {
  return topics[key]?.[0] ?? labelDimension(key)
}

export function chartFamilyName(key: string): string {
  return ({ bar: '项目构成', trend: '随时间变化', matrix: '分类交叉对比', forest: '两期占比差异',
    comparison: '跨期对比', kpi: '关键数字' } as Record<string, string>)[key] ?? '统计图'
}

export function chartTopic(datasetId: string) {
  const key = datasetId.replace(/^chart-dataset-/, '')
  if (key === 'validated-signals') return { title: '两期占比差异', question: '哪些类别的占比上升或下降了？' }
  if (key.startsWith('matrix-')) {
    const [x = '', y = ''] = key.slice(7).split('__')
    return { title: `${topicName(x)} × ${topicName(y)}`, question: `哪些${topicName(x)}和${topicName(y)}经常一起出现？` }
  }
  const [, grain, dimension = ''] = key.match(/^(snapshot|calendar_month|iso_week)-(.+)$/) ?? []
  const period = grain === 'iso_week' ? '每周' : '每月'
  if (dimension === 'source-activity') return { title: period + '收录量', question: `${period}新收录了多少项目，有多少已完成分析？` }
  if (!topics[dimension]) return { title: '项目样本', question: '收录的项目有哪些特点？' }
  const [name, question] = topics[dimension]
  return grain === 'snapshot' ? { title: name, question }
    : { title: period + '新增项目的' + name, question: `按${name}划分，各类项目的占比如何变化？` }
}

export function metricName(metric: { dimension?: string | null; dimension_value?: string | null; metric_id: string }): string {
  const [, dimension, value] = metric.metric_id.split('.')
  const key = metric.dimension ?? dimension
  const category = metric.dimension_value ?? value
  if (!key || !category) return '项目占比'
  return `${topicName(key)} · ${category === 'unknown' ? '资料未披露' : labelDimensionValue(key, category)}`
}

export function shareChangeText(signal: { metric_id: string; share_change_pp: number }): string {
  const unit = signal.metric_id.startsWith('iso_week.') ? '周' : '个月'
  const change = signal.share_change_pp
  const difference = Math.abs(change).toFixed(1)
  const reading = difference === '0.0' ? '变化不足 0.1 个百分点'
    : `${change > 0 ? '上升' : '下降'}了 ${difference} 个百分点`
  return `与前几${unit}相比，这类项目在新收录项目中的占比${reading}。`
}

export function comparisonQuestion(id: string): string {
  return id.startsWith('iso_week.') ? '与前几周相比，近期新收录项目中这类项目的占比变了多少？'
    : '与前几个月相比，近期新收录项目中这类项目的占比变了多少？'
}

export function timeBasisText(value: string): string {
  const labels: Record<string, string> = {
    'all-time snapshot by upstream_added_at': '截至本次统计，按名录收录日期汇总',
    'completed rolling periods by upstream_added_at / Asia/Shanghai': '按名录收录日期比较两个完整时段（北京时间）',
    'calendar_month by upstream_added_at / Asia/Shanghai': '按收录日期分月统计（北京时间）',
    'iso_week by upstream_added_at / Asia/Shanghai': '按收录日期分周统计，周一至周日（北京时间）',
    'upstream_added_at / Asia/Shanghai': '名录收录日期（北京时间）',
    upstream_added_at: '名录收录日期',
  }
  return labels[value] ?? value
}
