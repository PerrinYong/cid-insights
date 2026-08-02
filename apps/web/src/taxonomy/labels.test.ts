import { describe, expect, it } from 'vitest'

import { toProjectSummary, type ServingProject } from '@/data/serving'
import {
  labelClaimKind,
  labelDimension,
  labelDimensionValue,
  labelSimilaritySignal,
} from '@/taxonomy/labels'

const analyzedProject: ServingProject = {
  project_id: 'project-example',
  project_name: 'Example',
  developer_name: 'Example Dev',
  primary_url: 'https://example.com',
  status: 'active',
  collected_on: '2026-07-29',
  source_boards: ['general'],
  one_sentence: '用于验证分类展示的示例项目。',
  why_it_matters: '验证内部分类 ID 不会泄漏到项目卡片。',
  analysis_status: 'approved',
  primary_domain: 'developer_tools',
  primary_jtbd: 'build_software',
  user_tags: ['developers'],
  usage_contexts: [],
  product_forms: ['desktop'],
  ai_role: 'agentic',
  delivery_modes: ['local_first'],
  technology_tags: ['typescript'],
  evidence_coverage: 1,
  capability_tags: [
    'automation',
    'structured_research',
    'evidence_linking',
    'privacy_protection',
  ],
  key_takeaways: [],
  evidence_count: 4,
  inference_count: 1,
}

describe('taxonomy presentation labels', () => {
  it('maps controlled dimensions and values to reader-facing labels', () => {
    expect(labelDimension('primary_jtbd')).toBe('用户任务')
    expect(labelDimensionValue('primary_domain', 'developer_tools')).toBe('开发工具')
    expect(labelDimensionValue('ai_role', 'agentic')).toBe('Agent 工作流')
    expect(labelDimensionValue('capability', 'structured_research')).toBe('结构化研究')
    expect(labelDimension('human_need')).toBe('人类需要')
    expect(labelDimensionValue('human_need', 'learning_and_growth')).toBe('学习与成长')
    expect(labelDimensionValue('technical_domain', 'developer_experience')).toBe(
      '开发者体验',
    )
    expect(labelDimensionValue('technical_layer', 'service_and_api')).toBe(
      '服务与 API 层',
    )
  })

  it('keeps unknown future values visible instead of hiding them', () => {
    expect(labelDimension('future_dimension')).toBe('future_dimension')
    expect(labelDimensionValue('capability', 'future_capability')).toBe(
      'future_capability',
    )
    expect(labelClaimKind('future_claim')).toBe('future_claim')
  })

  it('localizes claim kinds and embedded similarity identifiers', () => {
    expect(labelClaimKind('source_fact')).toBe('来源事实')
    expect(labelClaimKind('reasoned_inference')).toBe('分析推断')
    expect(labelSimilaritySignal('共同任务：build_software')).toBe(
      '共同任务：构建软件',
    )
    expect(labelSimilaritySignal('共同领域：developer_tools')).toBe(
      '共同领域：开发工具',
    )
    expect(labelSimilaritySignal('核心能力重合')).toBe('核心能力重合')
  })

  it('produces project cards without raw capability identifiers', () => {
    expect(toProjectSummary(analyzedProject)).toMatchObject({
      domain: '开发工具',
      form: '桌面端',
      aiRole: 'Agent 工作流',
      status: '已上线',
      mechanisms: ['自动化', '结构化研究', '证据关联', '隐私保护'],
    })
  })
})
