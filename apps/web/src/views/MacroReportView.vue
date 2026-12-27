<script setup lang="ts">
import { computed, onMounted, ref, shallowRef, watch, watchEffect } from 'vue'
import { useRoute } from 'vue-router'
import { useDetailHead } from '@/seo/head'
import { reportPage } from '@/seo/report-page'
import { reportTopic } from '@/seo/report-topics'

import DataLoadErrorNotice from '@/components/data/DataLoadErrorNotice.vue'
import DataLoadingNotice from '@/components/data/DataLoadingNotice.vue'
import EvidenceGrade from '@/components/data/EvidenceGrade.vue'
import Breadcrumbs from '@/components/layout/Breadcrumbs.vue'
import SectionNav from '@/components/layout/SectionNav.vue'
import ResearchDetails from '@/components/presentation/ResearchDetails.vue'
import { reportStatistic } from '@/content/research-fields'
import { loadMacroReport, loadMacroReportIndex, loadReportProjects, type MacroClaim, type MacroReportDetailPayload } from '@/data/serving'

const route = useRoute()
const hasTopics = ref(false)
onMounted(async () => {
  try {
    const index = await loadMacroReportIndex()
    hasTopics.value = index.reports.some(report => report.report_type === 'topic')
  } catch {
    // A direct link to a report remains readable without its catalogue.
  }
})
const detail = shallowRef<MacroReportDetailPayload>()
const loadError = ref('')
const projectNames = ref(new Map<string, string>())
let requestNumber = 0

async function loadPageData(): Promise<void> {
  const request = ++requestNumber
  projectNames.value.clear()
  loadError.value = ''
  detail.value = undefined
  try {
    const loaded = await loadMacroReport(String(route.params.reportId))
    if (request !== requestNumber) return
    if (loaded.report.report_type === 'weekly') throw new Error('周度报告已退出公共端，请查看月度或长期趋势报告。')
    detail.value = loaded
    if (loaded.evidence.claims.some(claim => claim.project_ids.length)) {
      void loadReportProjects(loaded.report.report_id).then(({ projects }) => {
        if (request === requestNumber) projectNames.value = new Map(projects.map(p => [p.project_id, p.project_name]))
      }).catch(() => { /* Numbered project links remain available. */ })
    }
  } catch (error) {
    if (request !== requestNumber) return
    loadError.value = error instanceof Error ? error.message : '无法读取正式报告。'
  }
}

watch(() => route.params.reportId, loadPageData, { immediate: true })

const sections = computed(() => {
  const report = detail.value?.report
  if (!report) return []
  return [
    { id: 'business', label: '业务与商业', description: '用户问题、产品机会与商业约束', claims: report.business_findings },
    { id: 'technology', label: '技术与实现', description: '项目采用了哪些技术，解决了什么问题', claims: report.technology_findings },
    { id: 'cross', label: '需求与技术', description: '哪些技术常被用来解决这些问题', claims: report.cross_perspective_findings },
    { id: 'social', label: '使用环境', description: '需要、边界与使用环境', claims: report.social_findings },
    { id: 'watch', label: '有待验证的变化', description: '尚不足以形成稳定结论的方向', claims: report.watch_signals },
    { id: 'counter', label: '相反的证据', description: '哪些情况可能改变前面的判断', claims: report.counterevidence },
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

const currentChapter = ref('')
const article = ref<HTMLElement>()
watchEffect((onCleanup) => {
  const body = article.value
  if (!body) return
  const chapters = [...body.querySelectorAll<HTMLElement>('.report-section')]
  function locate() {
    let id = ''
    for (const chapter of chapters) {
      if (chapter.getBoundingClientRect().top > 200) break
      id = chapter.id
    }
    if (window.scrollY + window.innerHeight >= document.documentElement.scrollHeight - 2) id = 'watch-next'
    currentChapter.value = id
  }
  locate()
  window.addEventListener('scroll', locate, { passive: true })
  const resize = new ResizeObserver(locate)
  resize.observe(body)
  onCleanup(() => {
    resize.disconnect()
    window.removeEventListener('scroll', locate)
  })
}, { flush: 'post' })

function reportTypeLabel(type: string): string {
  return ({ weekly: '周报', monthly: '月报', quarterly: '季报', trend: '趋势报告', topic: '专题报告' } as Record<string, string>)[type] ?? '研究报告'
}

useDetailHead(
  () => detail.value?.report.report_id === route.params.reportId && detail.value ? reportPage(detail.value.report) : undefined,
  () => loadError.value,
)
</script>

<template>
  <div class="page macro-report">
    <SectionNav section="reports" :show-topic="hasTopics || detail?.report.report_type === 'topic'" :report-type="detail?.report.report_type" />
    <DataLoadErrorNotice v-if="loadError" :message="loadError" @retry="loadPageData" />
    <DataLoadingNotice v-else-if="!detail" message="正在核对报告与统计引用…" />

    <template v-else>
      <Breadcrumbs :current="detail.report.title" />
      <header class="report-header panel">
        <div>
          <p class="eyebrow">{{ reportTopic(detail.report, detail.report.data_version) || reportTypeLabel(detail.report.report_type) + ' · 核心发现' }}</p>
          <h1>{{ detail.report.title }}</h1>
          <p>{{ detail.report.executive_summary }}</p>
        </div>
        <dl aria-label="时间和样本范围">
          <div><dt>项目收录时段</dt><dd>{{ detail.report.period_start }}—{{ detail.report.period_end }}</dd></div>
          <div><dt>报告生成</dt><dd>{{ new Intl.DateTimeFormat('sv-SE', { timeZone: 'Asia/Shanghai' }).format(new Date(detail.report.generated_at)) }}</dd></div>
          <div><dt>核心结论</dt><dd>{{ claimCount }} 条</dd></div>
        </dl>
      </header>

      <section v-if="sections.length" class="findings panel" aria-labelledby="findings-title">
        <h2 id="findings-title">结论速览</h2>
        <p>每章选取第一条发现。点开标题，查看支持它的数据、案例和其他可能的解释。</p>
        <RouterLink v-for="section in sections" :key="section.id" :to="{ hash: '#' + section.id }">
          <span>{{ section.label }}</span>
          <strong>{{ section.claims[0]?.headline }}</strong>
          <span aria-hidden="true">↓</span>
        </RouterLink>
      </section>

      <div class="reader">
        <nav class="chapters" aria-label="报告目录">
          <p class="eyebrow">本篇目录</p>
          <RouterLink v-for="(section, i) in sections" :key="section.id" :to="{ hash: '#' + section.id }"
            :aria-current="currentChapter === section.id ? 'location' : undefined">
            <span>{{ String(i + 1).padStart(2, '0') }}</span>{{ section.label }}
          </RouterLink>
          <RouterLink :to="{ hash: '#watch-next' }" :aria-current="currentChapter === 'watch-next' ? 'location' : undefined">下一步关注什么</RouterLink>
        </nav>
        <div ref="article" class="reading-column">
            <section v-if="detail.report.data_health_summary" class="data-health panel"><p class="eyebrow">样本说明</p><h2>这份报告建立在什么数据上</h2><p>{{ detail.report.data_health_summary }}</p></section>

          <section v-for="(section, index) in sections" :key="section.id" :id="section.id" tabindex="-1" class="report-section">
            <header class="section-heading"><div><p class="eyebrow">发现 {{ index + 1 }}</p><h2>{{ section.label }}</h2><p>{{ section.description }}</p></div></header>
            <article v-for="claim in section.claims" :key="claim.claim_id" class="claim-card">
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
                  {{ reportStatistic(reference.field_path, reference.observed_value) }}
                </component>
              </div>
              <div v-if="claim.project_ids.length" class="claim-projects">
                <span>查看相关项目</span>
                <RouterLink v-for="(projectId, projectIndex) in claim.project_ids" :key="projectId" :to="`/projects/${projectId}`">{{ projectNames.get(projectId) ?? `代表项目 ${projectIndex + 1}` }} →</RouterLink>
              </div>
              <ResearchDetails title="替代解释与限制" summary="其他可能原因和不能外推的边界">
                <div class="claim-boundaries">
                  <div><h4>替代解释</h4><ul><li v-for="item in claim.alternative_explanations" :key="item">{{ item }}</li></ul></div>
                  <div><h4>限制与提醒</h4><ul><li v-for="item in [...claim.limitations, ...claim.caveats]" :key="item">{{ item }}</li></ul></div>
                </div>
              </ResearchDetails>
            </article>
          </section>

          <section id="watch-next" class="report-section watch-next panel" tabindex="-1"><div><h2>下一步关注什么</h2></div><ol><li v-for="item in detail.report.what_to_watch_next" :key="item">{{ item }}</li></ol></section>
          <ResearchDetails title="整份报告的解释边界" summary="这些限制适用于报告中的所有结论" open><ul><li v-for="item in detail.report.limitations" :key="item">{{ item }}</li></ul></ResearchDetails>
        </div>
      </div>
    </template>
  </div>
</template>

<style scoped>
.breadcrumbs { display: flex; gap: 8px; padding-top: 22px; color: var(--ink-faint); font-size: 12px; }
.breadcrumbs a { color: var(--blue); }
.report-header { display: grid; grid-template-columns: minmax(0, 790px) minmax(200px, 1fr); gap: 5%; padding: clamp(20px, 4vw, 54px); background: var(--surface); }
.report-header h1 { max-width: 960px; margin: 10px 0 20px; font: 600 clamp(28px, 3.3vw, 44px)/1.4 var(--font-sans); }
.report-header > div > p:last-child { max-width: 790px; color: var(--ink-soft); font: clamp(17px, 1.4vw, 18px)/1.85 var(--font-reading); margin: 0; }
.report-header dl { margin: 0; }
.report-header dl > div { padding: 12px 0; border-bottom: 1px solid var(--line); }
.report-header dt { color: var(--ink-faint); font-size: 13px; }
.findings { padding: clamp(16px, 2.4vw, 30px); }
.findings h2 { margin-bottom: 6px; font-size: 22px; }
.findings p, .claim-projects > span { color: var(--ink-soft); font-size: 14px; }
.findings a { display: grid; grid-template-columns: 9em 1fr auto; gap: 10px; align-items: baseline; padding: 14px 0; border-top: 1px solid var(--line); }
.findings a:last-child { padding-bottom: 0; }
.findings span { font-size: 14px; color: var(--blue); }
.findings strong { font-weight: 550; overflow-wrap: anywhere; }
@media (max-width: 680px) {
  .findings a { grid-template-columns: 1fr auto; gap: 4px; }
  .findings a span:first-child { grid-column: 1/-1; }
}
.report-header dd { margin: 3px 0 0; overflow-wrap: anywhere; font-family: var(--font-mono); font-size: 12px; }
.data-health { padding: 26px; border-left: 3px solid var(--gold); }
.data-health h2 { margin-bottom: 8px; }
.data-health p:last-child { margin: 0; color: var(--ink-soft); }
.reader { display: grid; grid-template-columns: 190px minmax(0, 790px); justify-content: center; gap: clamp(28px, 6vw, 84px); margin-top: 20px; }
.reading-column { min-width: 0; }
.chapters { align-self: start; position: sticky; top: 150px; max-height: calc(100vh - 166px); overflow-y: auto; }
.chapters a { display: flex; align-items: center; gap: 12px; min-height: 44px; border-left: 2px solid var(--line); padding-left: 14px; color: var(--ink-soft); font-size: 14px; }
.chapters span { font: 12px var(--font-mono); }
.chapters a:hover, .chapters [aria-current] { color: var(--blue); border-color: currentColor; }
.report-section { margin-block: 58px 36px; scroll-margin-top: 150px; }
.report-section:focus { outline: none; }
.report-section h2 { font-size: 27px; }
.claim-card { display: grid; grid-template-columns: minmax(0, 1fr); gap: 16px; padding-block: 28px; border-top: 1px solid var(--line); }
.claim-card__main h3 { margin: 10px 0 14px; font-size: clamp(20px, 2vw, 24px); }
.claim-card__main p, .data-health p:last-child, .watch-next li { margin: 0; color: var(--ink-soft); font: clamp(17px, 1.4vw, 18px)/1.85 var(--font-reading); }
.claim-card__references { display: flex; flex-wrap: wrap; gap: 6px 20px; align-items: baseline; padding: 14px 16px; background: var(--surface); }
.claim-card__references > span:first-child { flex-basis: 100%; color: var(--ink-faint); font-size: 13px; }
.reference-chip { font-size: 14px; font-variant-numeric: tabular-nums; }
.claim-projects { display: flex; flex-wrap: wrap; gap: 10px 22px; }
.claim-projects a, a.reference-chip { color: var(--blue); text-decoration: underline; text-underline-offset: 4px; text-decoration-color: var(--line-strong); }
.claim-projects a:hover, a.reference-chip:hover { color: var(--blue); text-decoration-color: currentColor; }
.claim-boundaries { display: grid; grid-template-columns: 1fr 1fr; gap: 30px; }
.claim-boundaries li, .macro-report :deep(.research-details li) { margin-bottom: 7px; color: var(--ink-soft); }
.watch-next { display: grid; gap: 8px; padding: 30px; border-left: 3px solid var(--blue); }
.watch-next ol { margin: 0; color: var(--ink-soft); }
@media (max-width: 900px) {
  .reader { grid-template-columns: minmax(0, 1fr); margin: 0; }
  .chapters { position: static; display: grid; grid-template-columns: 1fr 1fr; max-height: none; }
  .chapters .eyebrow { grid-column: 1 / -1; }
  .chapters a { padding-left: 6px; gap: 6px; font-size: 13px; }
  .report-header { gap: 16px; }
  .report-header dl { display: flex; flex-wrap: wrap; gap: 8px 20px; }
  .report-section { margin-block: 36px 22px; }
  .data-health, .watch-next { padding: 18px; }

  .report-header, .claim-boundaries, .watch-next { grid-template-columns: 1fr; }
}
</style>
