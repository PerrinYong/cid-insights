import { labelDimensionValue } from '@/taxonomy/labels'
import type { OverviewMetric, ProjectSummary } from '@/types/view-models'
import type { CountMetric, ServingProject } from '@/types/serving'

export function toProjectSummary(project: ServingProject): ProjectSummary {
  return {
    id: project.project_id,
    name: project.project_name,
    summary: project.one_sentence,
    whyItMatters: project.why_it_matters ?? '该项目尚未完成证据约束的 Agent 分析。',
    domain: project.primary_domain
      ? labelDimensionValue('primary_domain', project.primary_domain)
      : '待分析',
    form: project.product_forms[0]
      ? labelDimensionValue('product_form', project.product_forms[0])
      : '待分析',
    aiRole: project.ai_role
      ? labelDimensionValue('ai_role', project.ai_role)
      : '待分析',
    status: labelDimensionValue('status', project.status),
    analysisState:
      project.analysis_status === 'approved'
        ? 'verified'
        : project.analysis_status === 'stale'
          ? 'review'
          : 'pending',
    collectedOn: project.collected_on ?? '未知',
    mechanisms: project.capability_tags
      .slice(0, 4)
      .map((capability) => labelDimensionValue('capability', capability)),
    takeaways: project.key_takeaways,
    evidenceCount: project.evidence_count,
    inferenceCount: project.inference_count,
    analysisAgent: project.analysis_agent ?? undefined,
    analysisModel: project.analysis_model ?? undefined,
    analysisPromptVersion: project.analysis_prompt_version ?? undefined,
  }
}

export function toOverviewMetric(metric: CountMetric): OverviewMetric {
  const isRatio = metric.unit === 'ratio'
  return {
    label: metric.label,
    value: isRatio
      ? new Intl.NumberFormat('zh-CN', {
          style: 'percent',
          maximumFractionDigits: 1,
        }).format(metric.value)
      : new Intl.NumberFormat('zh-CN').format(metric.value),
    context:
      metric.denominator != null
        ? `${new Intl.NumberFormat('zh-CN').format(metric.numerator)} / ${new Intl.NumberFormat('zh-CN').format(metric.denominator)}`
        : '确定性程序计算',
    tone:
      metric.metric_id.includes('coverage')
        ? metric.value < 0.75
          ? 'gold'
          : 'blue'
        : 'ink',
  }
}

export function formatGeneratedAt(value: string): string {
  return new Intl.DateTimeFormat('zh-CN', {
    dateStyle: 'medium',
    timeStyle: 'short',
    timeZone: 'Asia/Shanghai',
  }).format(new Date(value))
}
