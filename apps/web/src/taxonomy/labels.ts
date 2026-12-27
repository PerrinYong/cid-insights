import { reactive } from 'vue'
import defaults from './values.json'

const dimensionLabels = reactive<Record<string, Record<string, string>>>({ ...defaults })

const dimensionNameLabels = reactive<Record<string, string>>({
  primary_domain: '主领域',
  product_form: '产品形态',
  ai_role: 'AI 角色',
  status: '项目状态',
  source_board: '来源板面',
  target_user: '目标用户',
  primary_jtbd: '用户任务',
  delivery_mode: '交付方式',
  capability: '核心能力',
  human_need: '人类需要',
  technical_domain: '技术范畴',
  technical_layer: '技术层级',
  technology: '明确技术',
  pricing_model: '定价模式',
  monetization_status: '商业化状态',
  open_source: '开源状态',
})

const claimKindLabels: Record<string, string> = {
  source_fact: '来源事实',
  code_fact: '代码证据',
  structured_extraction: '结构化提取',
  reasoned_inference: '分析推断',
  editorial_interpretation: '编辑洞察',
}

export function labelDimension(dimension: string): string {
  return dimensionNameLabels[dimension] ?? dimension
}

export function labelDimensionValue(dimension: string, value: string): string {
  const labels = dimensionLabels[dimension]
  const key = dimension === 'pricing_model' ? value.toLowerCase().replace(/[ -]/g, '_') : value
  return labels?.[value] ?? labels?.[key] ?? value
}

export function labelClaimKind(kind: string): string {
  return claimKindLabels[kind] ?? kind
}

export function labelSimilaritySignal(signal: string): string {
  const commonTaskPrefix = '共同任务：'
  if (signal.startsWith(commonTaskPrefix)) {
    return `${commonTaskPrefix}${labelDimensionValue('primary_jtbd', signal.slice(commonTaskPrefix.length))}`
  }

  const commonDomainPrefix = '共同领域：'
  if (signal.startsWith(commonDomainPrefix)) {
    return `${commonDomainPrefix}${labelDimensionValue('primary_domain', signal.slice(commonDomainPrefix.length))}`
  }

  return signal
}

export function installPresentationLabels(registry: {
  dimension_names: Record<string, string>
  value_labels: Record<string, Record<string, string>>
}): void {
  Object.assign(dimensionNameLabels, registry.dimension_names)
  for (const [dimension, labels] of Object.entries(registry.value_labels)) {
    dimensionLabels[dimension] = {
      ...(dimensionLabels[dimension] ?? {}),
      ...labels,
    }
  }
}
