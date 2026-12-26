<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'

import DataLoadErrorNotice from '@/components/data/DataLoadErrorNotice.vue'
import DataLoadingNotice from '@/components/data/DataLoadingNotice.vue'
import EvidenceGrade from '@/components/data/EvidenceGrade.vue'
import TimeScope from '@/components/data/TimeScope.vue'
import Breadcrumbs from '@/components/layout/Breadcrumbs.vue'
import SectionNav from '@/components/layout/SectionNav.vue'
import ResearchDetails from '@/components/presentation/ResearchDetails.vue'
import { loadMacroReport, type MacroClaim, type MacroReportDetailPayload } from '@/data/serving'

const route = useRoute()
const detail = ref<MacroReportDetailPayload>()
const loadError = ref('')

async function loadPageData(): Promise<void> {
  loadError.value = ''
  detail.value = undefined
  try {
    const loaded = await loadMacroReport(String(route.params.reportId))
    if (loaded.report.report_type === 'weekly') throw new Error('周度报告已退出公共端，请查看月度或长期趋势报告。')
    detail.value = loaded
  } catch (error) {
    loadError.value = error instanceof Error ? error.message : '无法读取正式报告。'
  }
}

watch(() => route.params.reportId, loadPageData, { immediate: true })

const sections = computed(() => {
  const report = detail.value?.report
  if (!report) return []
  return [
    { id: 'business', label: '业务与商业', description: '用户问题、产品机会与商业约束', claims: report.business_findings },
    { id: 'technology', label: '技术与实现', description: '能力、技术领域与实现层级', claims: report.technology_findings },
    { id: 'cross', label: '跨视角发现', description: '业务任务与技术机制如何共同出现', claims: report.cross_perspective_findings },
    { id: 'social', label: '社会与使用情境', description: '需要、边界与使用环境', claims: report.social_findings },
    { id: 'watch', label: '后续观察信号', description: '尚不足以形成稳定结论的方向', claims: report.watch_signals },
    { id: 'counter', label: '反证与相反信号', description: '防止单一路径解释数据', claims: report.counterevidence },
  ].filter((section) => section.claims.length)
})
const claimCount = computed(() => sections.value.reduce((sum, section) => sum + section.claims.length, 0))

function claimEvidence(claim: MacroClaim) {
  if (!detail.value) return []
  const referenceIds = detail.value.evidence.claims.find(
    (item) => item.claim_id === claim.claim_id,
  )?.statistic_reference_ids ?? []
  const known = new Set(referenceIds)
  return detail.value.evidence.statistics.filter((item) => known.has(item.statistic_reference_id))
}

function referenceRoute(kind: string, sourceId: string): string | undefined {
  if (kind === 'insight_candidate') return `/analytics/trends/${sourceId}`
  if (kind === 'matrix') return `/analytics/relationships/${sourceId}`
  if (kind === 'chart') return `/analytics/research/charts#${sourceId}`
  if (kind === 'comparison') return '/analytics/research/comparisons'
  if (kind === 'trend') return '/analytics/research/trends'
  if (kind === 'rolling_window') return '/analytics/research/rolling-windows'
  if (kind === 'metric') return '/analytics/research/metric-definitions'
  return undefined
}

function referenceKindLabel(kind: string): string {
  return ({ insight_candidate: '趋势信号', matrix: '关系矩阵', chart: '研究图表', comparison: '周期比较', trend: '趋势模型', rolling_window: '滚动窗口', metric: '指标定义' } as Record<string,string>)[kind] ?? '统计证据'
}

function formatObserved(value: string | number | boolean | null): string {
  if (typeof value === 'number') return new Intl.NumberFormat('zh-CN', { maximumFractionDigits: 4 }).format(value)
  if (value == null) return '无值'
  return String(value)
}

function reportTypeLabel(type: string): string {
  return ({ weekly: '周报', monthly: '月报', quarterly: '季报', trend: '趋势报告', topic: '专题报告' } as Record<string, string>)[type] ?? '研究报告'
}
</script>

<template>
  <div class="page macro-report">
    <SectionNav section="reports" />
    <DataLoadErrorNotice v-if="loadError" :message="loadError" @retry="loadPageData" />
    <DataLoadingNotice v-else-if="!detail" message="正在核对报告与统计引用…" />

    <template v-else>
      <Breadcrumbs :current="detail.report.title" />
      <TimeScope :scope="detail.report.report_type === 'monthly' ? 'monthly_increment' : 'trend'" :period-start="detail.report.period_start" :period-end="detail.report.period_end" :data-updated-at="detail.report.generated_at" />
      <header class="report-header panel">
        <div>
          <p class="eyebrow">{{ reportTypeLabel(detail.report.report_type) }} · 统计引用已核对</p>
          <h1>{{ detail.report.title }}</h1>
          <p>{{ detail.report.executive_summary }}</p>
        </div>
        <dl>
          <div><dt>报告窗口</dt><dd>{{ detail.report.period_start }}—{{ detail.report.period_end }}</dd></div>
          <div><dt>报告生成</dt><dd>{{ detail.report.generated_at.slice(0, 10) }}</dd></div>
          <div><dt>核心结论</dt><dd>{{ claimCount }} 条</dd></div>
        </dl>
      </header>

      <section v-if="detail.report.data_health_summary" class="data-health panel"><p class="eyebrow">先看数据边界</p><h2>这份报告建立在什么数据上</h2><p>{{ detail.report.data_health_summary }}</p></section>

      <section v-for="(section, index) in sections" :key="section.id" class="report-section">
        <header class="section-heading"><div><p class="eyebrow">发现 {{ index + 1 }}</p><h2>{{ section.label }}</h2><p>{{ section.description }}</p></div></header>
        <article v-for="claim in section.claims" :key="claim.claim_id" class="claim-card panel">
          <div class="claim-card__main">
            <EvidenceGrade v-if="claim.evidence_grade" :grade="claim.evidence_grade" />
            <h3>{{ claim.headline }}</h3>
            <p>{{ claim.statement }}</p>
          </div>
          <div class="claim-card__references">
            <span>支持这条结论的数据</span>
            <component
              :is="referenceRoute(reference.source_kind, reference.source_id) ? 'RouterLink' : 'span'"
              v-for="reference in claimEvidence(claim)"
              :key="reference.statistic_reference_id"
              class="reference-chip"
              :to="referenceRoute(reference.source_kind, reference.source_id)"
            >
              {{ referenceKindLabel(reference.source_kind) }} · {{ formatObserved(reference.observed_value) }}
            </component>
          </div>
          <div v-if="claim.project_ids.length" class="claim-projects">
            <RouterLink v-for="(projectId, projectIndex) in claim.project_ids" :key="projectId" :to="`/projects/${projectId}`">代表项目 {{ projectIndex + 1 }} →</RouterLink>
          </div>
          <ResearchDetails title="替代解释与限制" summary="置信度、反例和不能外推的边界">
            <div class="claim-boundaries">
              <div><h4>替代解释</h4><ul><li v-for="item in claim.alternative_explanations" :key="item">{{ item }}</li></ul></div>
              <div><h4>限制与提醒</h4><ul><li v-for="item in [...claim.limitations, ...claim.caveats]" :key="item">{{ item }}</li></ul></div>
            </div>
          </ResearchDetails>
        </article>
      </section>

      <section class="watch-next panel"><div><p class="eyebrow">What to watch next</p><h2>下一步关注什么</h2></div><ol><li v-for="item in detail.report.what_to_watch_next" :key="item">{{ item }}</li></ol></section>
      <ResearchDetails title="整份报告的解释边界" summary="这些限制适用于报告中的所有结论" open><ul><li v-for="item in detail.report.limitations" :key="item">{{ item }}</li></ul></ResearchDetails>
    </template>
  </div>
</template>

<style scoped>
.breadcrumbs { display: flex; gap: 8px; padding-top: 22px; color: var(--ink-faint); font-size: 12px; }
.breadcrumbs a { color: var(--blue); }
.report-header { display: grid; grid-template-columns: minmax(0, 1fr) 320px; gap: 44px; padding: clamp(28px, 5vw, 62px); border-top: 3px solid var(--blue); }
.report-header h1 { max-width: 960px; margin: 10px 0 20px; font-size: clamp(38px, 5vw, 64px); line-height: 1.08; }
.report-header > div > p:last-child { max-width: 920px; color: var(--ink-soft); font-size: 18px; }
.report-header dl { margin: 0; }
.report-header dl > div { padding: 12px 0; border-bottom: 1px solid var(--line); }
.report-header dt { color: var(--ink-faint); font-size: 11px; }
.report-header dd { margin: 3px 0 0; overflow-wrap: anywhere; font-family: var(--font-mono); font-size: 12px; }
.data-health { padding: 26px; border-left: 3px solid var(--gold); }
.data-health h2 { margin-bottom: 8px; }
.data-health p:last-child { margin: 0; color: var(--ink-soft); }
.report-section { display: grid; gap: 14px; }
.claim-card { display: grid; gap: 18px; padding: clamp(22px, 4vw, 38px); }
.claim-card__main h3 { max-width: 900px; margin: 14px 0 12px; font-size: clamp(24px, 3vw, 36px); }
.claim-card__main p { max-width: 980px; margin: 0; color: var(--ink-soft); font-size: 16px; }
.claim-card__references { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
.claim-card__references > span:first-child { color: var(--ink-faint); font-size: 11px; }
.reference-chip { padding: 5px 8px; border: 1px solid var(--line); border-radius: 999px; color: var(--blue); font-family: var(--font-mono); font-size: 10px; }
.claim-projects { display: flex; gap: 10px; }
.claim-projects a { color: var(--blue); font-size: 12px; }
.claim-boundaries { display: grid; grid-template-columns: 1fr 1fr; gap: 30px; }
.claim-boundaries li, .macro-report :deep(.research-details li) { margin-bottom: 7px; color: var(--ink-soft); }
.watch-next { display: grid; grid-template-columns: 0.6fr 1.4fr; gap: 38px; padding: 30px; border-left: 3px solid var(--blue); }
.watch-next ol { margin: 0; color: var(--ink-soft); }
@media (max-width: 760px) {
  .report-header, .claim-boundaries, .watch-next { grid-template-columns: 1fr; }
}
</style>
