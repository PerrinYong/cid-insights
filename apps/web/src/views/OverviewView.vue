<script setup lang="ts">
import { metricName, shareChangeText } from '@/content/metric-labels'
import { computed, onMounted, ref, shallowRef } from 'vue'

import EvidenceGrade from '@/components/data/EvidenceGrade.vue'
import DataLoadErrorNotice from '@/components/data/DataLoadErrorNotice.vue'
import DataLoadingNotice from '@/components/data/DataLoadingNotice.vue'
import MeaningBoundary from '@/components/data/MeaningBoundary.vue'
import ModuleMap from '@/components/presentation/ModuleMap.vue'
import ProjectComposition from '@/components/projects/ProjectComposition.vue'
import ProjectTagGroups from '@/components/projects/ProjectTagGroups.vue'
import ReportCard from '@/components/reports/ReportCard.vue'
import {
  loadMacroReportIndex,
  loadOverview,
  loadSignalIndex,
  type MacroReportIndexPayload,
  type OverviewPayload,
  type SignalIndexPayload,
} from '@/data/serving'
import { labelDimensionValue } from '@/taxonomy/labels'

const overview = shallowRef<OverviewPayload>()
const signals = shallowRef<SignalIndexPayload>()
const reports = shallowRef<MacroReportIndexPayload>()
const loadError = ref('')
const signalError = ref('')
const reportError = ref('')

async function loadSignals() {
  signalError.value = ''
  try { signals.value = await loadSignalIndex() }
  catch { signalError.value = '暂时无法读取近期趋势，其他内容仍可浏览。' }
}

async function loadReports() {
  reportError.value = ''
  try { reports.value = await loadMacroReportIndex() }
  catch { reportError.value = '暂时无法读取报告目录，请稍后重试。' }
}

const projectQuery = ref('')
const selectedDomain = ref('')
const modules = [
  { icon: 'projects', label: '找同类项目', route: '/projects', summary: '按需求找案例，对比解决办法' },
  { icon: 'trends', label: '看数据与趋势', route: '/analytics', summary: '比较不同时期，找出占比变化' },
  { icon: 'reports', label: '读分析报告', route: '/reports', summary: '了解变化的可能原因和证据' },
] as const

const examples = computed(() => overview.value?.highlighted_analyses.filter(project =>
  project.analysis_status === 'approved' && project.one_sentence && (project.why_it_matters || project.key_takeaways?.length),
) ?? [])
const selectedExample = ref<string | undefined>(history.state?.cidExample)
const exampleIndex = computed(() => Math.max(0, examples.value.findIndex(p => p.project_id === selectedExample.value)))
const example = computed(() => examples.value[exampleIndex.value])

function stepExample(delta: number) {
  const size = examples.value.length
  selectedExample.value = examples.value[(exampleIndex.value + delta + size) % size]?.project_id
  // Keep the selection on this history entry without adding a Back step per click.
  history.replaceState({ ...history.state, cidExample: selectedExample.value }, '')
}

async function loadPageData(): Promise<void> {
  loadError.value = ''
  try {
    overview.value = await loadOverview()
  } catch (error) {
    loadError.value = error instanceof Error ? error.message : '无法读取总览数据。'
  }
}
onMounted(() => {
  void loadPageData()
  void loadSignals()
  void loadReports()
})

const metric = (id: string) => overview.value?.metrics.find((item) => item.metric_id === id)
const calendarDate = (date: string) => new Intl.DateTimeFormat('sv-SE', { timeZone: 'Asia/Shanghai' }).format(new Date(date))
const snapshotDate = computed(() => overview.value?.meta.source_snapshot_generated_at ?? overview.value?.meta.generated_at)
const latestCompleteMonth = computed(() => {
  if (!overview.value || !snapshotDate.value) return undefined
  const snapshotMonth = calendarDate(snapshotDate.value).slice(0, 7)
  return [...overview.value.monthly_collection].reverse().find((item) => item.month < snapshotMonth)
})
const domains = computed(() => overview.value?.distributions.find(item => item.dimension === 'primary_domain'))
const leadingSignals = computed(() => (signals.value?.signals ?? []).filter((item) => item.evidence_grade !== 'insufficient').slice(0, 4))
const publicReports = computed(() => {
  const items = (reports.value?.reports ?? []).filter((item) => item.report_type !== 'weekly')
  return items.filter((report, i) => items.findIndex(item => item.report_type === report.report_type) === i).slice(0, 2)
})
const latestProjects = computed(() => overview.value?.latest_projects.slice(0, 8) ?? [])
const percent = (value: number) => new Intl.NumberFormat('zh-CN', { style: 'percent', maximumFractionDigits: 1 }).format(value)
</script>

<template>
  <div class="page overview-page">
    <DataLoadErrorNotice v-if="loadError && !overview" :message="loadError" @retry="loadPageData" />
    <DataLoadingNotice v-else-if="!overview" message="正在读取当前项目样本…" />

    <template v-if="overview">
      <section class="hero">
        <div class="hero__copy">
          <h1>项目总览</h1>
          <p>看看中国独立开发者做了什么，哪些做法值得借鉴。</p>
        </div>
        <form class="hero-search" role="search" @submit.prevent="$router.push({
          path: '/projects',
          query: { domain: selectedDomain || undefined, q: projectQuery.trim() || undefined },
        })">
          <select v-if="domains?.items.length" v-model="selectedDomain" aria-label="选择项目领域">
            <option value="">全部领域</option>
            <option v-for="item in domains.items" :key="item.value" :value="item.value">
              {{ labelDimensionValue('primary_domain', item.value) }}
            </option>
          </select>
          <input v-model="projectQuery" type="search" aria-label="搜索项目库" placeholder="试试「翻译」或「记账」" />
          <button class="button button--primary">查找项目</button>
        </form>
      </section>

      <section>
        <h2 class="entry-heading">从你关心的问题开始</h2>
        <ModuleMap :modules="modules" label="从你关心的问题开始" />
      </section>

      <section v-if="example" class="case-study panel" aria-label="项目速读">
        <header>
          <h2>项目速读</h2>
          <div v-if="examples.length > 1" class="case-controls">
            <button type="button" aria-label="上一个案例" @click="stepExample(-1)">←</button>
            <span>{{ exampleIndex + 1 }} / {{ examples.length }}</span>
            <button type="button" aria-label="下一个案例" @click="stepExample(1)">下一个 →</button>
          </div>
        </header>
        <div class="case-content" aria-live="polite" aria-atomic="true">
          <div>
            <h3><RouterLink :to="`/projects/${example.project_id}`">{{ example.project_name }}</RouterLink></h3>
            <p>{{ example.one_sentence }}</p>
          </div>
          <div>
            <h3>有什么值得借鉴？</h3>
            <p>{{ example.why_it_matters || example.key_takeaways[0] }}</p>
            <RouterLink class="text-link" :to="`/projects/${example.project_id}`">查看做法与依据 →</RouterLink>
          </div>
        </div>
      </section>

      <aside aria-label="时间和样本范围">
        <header class="section-heading"><div><h2>当前样本快照</h2><p>已分析 {{ overview.meta.analyzed_sample_size.toLocaleString('zh-CN') }} 个项目。以下占比仅描述收录项目，不能推算市场份额。</p></div></header>
        <dl class="hero__facts">
          <div class="snapshot-card"><dt>收录项目</dt><dd><strong>{{ overview.meta.sample_size.toLocaleString('zh-CN') }}</strong></dd></div>
          <div><dt>开发者</dt><dd>{{ metric('developers_total')?.value.toLocaleString('zh-CN') ?? '暂无' }}</dd></div>
          <div><dt>{{ latestCompleteMonth?.month }} 新增收录</dt><dd>{{ latestCompleteMonth?.count ?? '暂无' }}</dd></div>
          <div><dt>名录更新日期</dt><dd>{{ snapshotDate ? calendarDate(snapshotDate) : '暂无' }}</dd></div>
        </dl>
      </aside>

      <ProjectComposition :distributions="overview.distributions" />

      <section>
        <header class="section-heading"><div><h2>近期趋势</h2><p>比较两段时间内新收录的项目。占比从 20% 升至 25%，就增加了 5 个百分点。</p></div><RouterLink class="text-link" to="/analytics/trends">查看全部趋势 →</RouterLink></header>
        <DataLoadErrorNotice v-if="signalError" :message="signalError" @retry="loadSignals" />
        <DataLoadingNotice v-else-if="!signals" message="趋势信号正在单独加载…" />
        <div v-else-if="leadingSignals.length" class="signal-grid">
          <RouterLink v-for="signal in leadingSignals" :key="signal.insight_id" class="signal-card panel" :to="`/analytics/trends/${signal.insight_id}`">
            <div><EvidenceGrade :grade="signal.evidence_grade" /></div>
            <h3>{{ metricName(signal) }}</h3><p>{{ shareChangeText(signal) }}</p>
            <dl><div><dt>此前占比</dt><dd>{{ percent(signal.baseline_share) }}</dd></div><div><dt>近期占比</dt><dd>{{ percent(signal.recent_share) }}</dd></div></dl>
            <small>代表项目：{{ signal.representative_projects.slice(0, 3).map((item) => item.project_name).join('、') || '暂无公开项目' }}</small>
            <b>查看完整趋势 <span aria-hidden="true">→</span></b>
          </RouterLink>
        </div>
        <div v-else class="panel empty-block">暂时没有足够的证据说明哪些方向发生了变化。</div>
      </section>

      <MeaningBoundary />

      <section>
        <header class="section-heading"><div><h2>最新分析报告</h2><p>先读结论，再从报告里的案例核对它适用于哪些场景。</p></div><RouterLink class="text-link" to="/reports">查看全部报告 →</RouterLink></header>
        <DataLoadErrorNotice v-if="reportError" :message="reportError" @retry="loadReports" />
        <DataLoadingNotice v-else-if="!reports" message="正式报告正在单独加载…" />
        <div v-else-if="publicReports.length" class="report-grid"><ReportCard v-for="report in publicReports" :key="report.report_id" :report="report" :version="reports?.data_version" /></div>
        <div v-else class="panel empty-block">暂时没有可阅读的报告。</div>
      </section>

      <section>
        <header class="section-heading"><div><h2>最新收录项目</h2><p>“最新收录”表示最近进入当前项目样本，不等于项目最近发布。</p></div><RouterLink class="text-link" to="/projects">浏览完整项目库 →</RouterLink></header>
        <div class="latest-projects">
          <article v-for="project in latestProjects" :key="project.project_id" class="latest-project panel">
            <div class="latest-project__meta"><span>收录于 {{ project.collected_on ?? '时间未知' }}</span><span>{{ project.developer_name }}</span></div>
            <h3><RouterLink :to="`/projects/${project.project_id}`">{{ project.project_name }}</RouterLink></h3>
            <p>{{ project.one_sentence }}</p>
            <ProjectTagGroups :project="project" compact />
            <RouterLink class="text-link" :to="`/projects/${project.project_id}`">查看完整项目分析 →</RouterLink>
          </article>
        </div>
      </section>
    </template>
  </div>
</template>

<style scoped>
.overview-page { gap: clamp(26px, 2.4vw, 36px); }
.hero {
  display: grid;
  grid-template-columns: 1fr minmax(425px, .88fr);
  gap: 32px;
  align-items: center;
  padding-top: clamp(28px, 3.5vw, 48px);
}
.hero h1 { margin: 0 0 6px; font-size: clamp(28px, 2.5vw, 34px); font-weight: 650; }
.hero__copy p { margin: 0; color: var(--ink-soft); }
.hero-search {
  display: flex;
  align-items: center;
  padding: 4px;
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-md);
  background: var(--surface);
  box-shadow: var(--shadow-soft);
}
.hero-search:focus-within { border-color: var(--focus); }
.hero-search input, .hero-search select { border: 0; background: var(--surface); font-size: 15px; }
.hero-search select { max-width: 32%; height: 44px; padding-inline: 8px; cursor: pointer; }
.hero-search input { flex: 1; min-width: 0; padding: 4px 12px; }
.hero-search select + input { margin-left: 6px; border-left: 1px solid var(--line); }
.hero-search input::placeholder { color: var(--ink-faint); }
.hero-search button { white-space: nowrap; padding-inline: 20px; }
.hero__facts { display: grid; grid-template-columns: repeat(4, minmax(0,1fr)); margin: 0; padding-block: 24px; border: 1px solid var(--line); border-radius: var(--radius-md); background: var(--surface); box-shadow: var(--shadow-soft); }
.hero__facts > div { padding-left: clamp(18px, 2vw, 30px); border-left: 1px solid var(--line); }
.hero__facts > div:first-child { border-left: 0; }
.hero__facts dt { color: var(--ink-faint); font-size: 13px; }
.hero__facts dd { margin: 7px 0 0; font: 600 clamp(22px, 2vw, 30px)/1.3 var(--font-sans); font-variant-numeric: tabular-nums; letter-spacing: -.025em; }
.hero__facts strong { font-weight: inherit; letter-spacing: normal; }
.section-heading h2, .entry-heading { font-size: 21px; }
.entry-heading { margin-bottom: 14px; }
.section-heading p, .section-heading a { font-size: 14px; }
.case-study { padding: 16px clamp(18px,2vw,30px) 24px; }
.case-study header, .case-controls { display: flex; align-items: center; justify-content: space-between; gap: 10px; }
.case-study header { padding-bottom: 12px; margin-bottom: 18px; border-bottom: 1px solid var(--line); }
.case-study h2 { font-size: 16px; margin: 0; color: var(--blue); }
.case-controls { color: var(--ink-faint); font-size: 13px; font-variant-numeric: tabular-nums; }
.case-controls button { min-height: 38px; min-width: 38px; border-radius: var(--radius-sm); cursor: pointer; background: var(--surface); color: var(--blue); font-size: 14px; }
.case-controls button:hover { background: var(--blue-soft); }
.case-content { display: grid; grid-template-columns: 1fr 1fr; gap: 5%; }
.case-content h3 { font-size: 22px; margin: 0 0 8px; }
.case-content p { margin: 0; color: var(--ink-soft); line-height: 1.85; }
.case-content > div + div { border-left: 2px solid var(--accent); padding-left: 24px; }
.case-content > div + div h3 { font-size: 17px; }
.case-content .text-link { display: inline-block; margin-top: 8px; font-size: 14px; }
.signal-grid, .report-grid { display: grid; grid-template-columns: repeat(2, minmax(0,1fr)); gap: 14px; }
.signal-card { display: grid; gap: 12px; padding: 22px; transition: border-color 160ms ease, transform 160ms ease; }
.signal-card:hover { border-color: var(--blue); transform: translateY(-2px); }
.signal-card > div:first-child, .latest-project__meta { display: flex; gap: 12px; justify-content: space-between; color: var(--ink-faint); font-size: 13px; }
.signal-card h3 { margin: 0; font-size: 22px; }
.signal-card p { margin: 0; color: var(--ink-soft); }
.signal-card dl { display: flex; gap: 28px; margin: 0; }
.signal-card dl div { display: grid; }
.signal-card dt, .signal-card small { color: var(--ink-faint); font-size: 13px; }
.signal-card dd { margin: 0; font-family: var(--font-mono); font-size: 18px; font-weight: 700; }
.signal-card b { color: var(--blue); font-size: 13px; }
.latest-projects { display: grid; grid-template-columns: repeat(2,minmax(0,1fr)); gap: 14px; }
.latest-project { display: grid; gap: 13px; align-content: start; padding: 22px; }
.latest-project h3 { margin: 0; font-size: 23px; }
.latest-project > p { margin: 0; color: var(--ink-soft); }
.empty-block { padding: 24px; color: var(--ink-soft); }
@media (max-width: 1000px) {
  .hero { grid-template-columns: 1fr; gap: 22px; }
  .hero-search { max-width: 600px; }
}
@media (max-width: 820px) {
  .hero__facts { grid-template-columns: 1fr 1fr; row-gap: 20px; }
  .hero__facts > div:nth-child(odd) { border-left: 0; }
  .hero__facts > div { padding-left: 14px; }
  .hero__facts dd { font-size: clamp(18px, 5vw, 22px); }
}
@media (max-width: 680px) {
  .overview-page { gap: 20px; }
  .case-content, .signal-grid, .report-grid, .latest-projects { grid-template-columns: 1fr; }
  .hero h1 { font-size: clamp(24px, 7vw, 30px); text-wrap: wrap; }
  .hero__copy p { font-size: 15px; }
  .hero { padding-top: 18px; gap: 12px; }
  .entry-heading { font-size: 18px; margin-bottom: 10px; }
  .hero-search { display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: 8px; padding: 0; background: transparent; border: none; box-shadow: none; }
  .hero-search select { grid-column: 1 / -1; max-width: none; width: 100%; }
  .hero-search input, .hero-search select, .hero-search select + input {
    margin: 0; height: 44px; border: 1px solid var(--line-strong); border-radius: var(--radius-sm);
  }
  .hero-search button { padding-inline: 12px; }
  .section-heading { gap: 8px; }
  .case-content { gap: 16px; }
  .case-content > div + div { padding-left: 14px; }
  .case-study header { margin-bottom: 12px; padding-bottom: 6px; }
  .case-controls { gap: 4px; }
  .case-controls button { min-height: 44px; }
}
</style>
