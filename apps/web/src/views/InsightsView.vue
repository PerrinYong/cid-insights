<script setup lang="ts">
import { metricName, shareChangeText } from '@/content/metric-labels'
import { localTasks } from '@/projects/research-links'
import { computed, onMounted, ref, shallowRef } from 'vue'

import EvidenceGrade from '@/components/data/EvidenceGrade.vue'
import DataLoadErrorNotice from '@/components/data/DataLoadErrorNotice.vue'
import DataLoadingNotice from '@/components/data/DataLoadingNotice.vue'
import MeaningBoundary from '@/components/data/MeaningBoundary.vue'
import TimeScope from '@/components/data/TimeScope.vue'
import SectionNav from '@/components/layout/SectionNav.vue'
import AnalysisPrimer from '@/components/presentation/AnalysisPrimer.vue'
import ReportCard from '@/components/reports/ReportCard.vue'
import {
  loadMacroReportIndex,
  loadOverview,
  loadPresentationCoverageSummary,
  loadSignalIndex,
  type MacroReportIndexPayload,
  type OverviewPayload,
  type PresentationCoverageSummaryPayload,
  type SignalIndexPayload,
} from '@/data/serving'
import ModuleMap from '@/components/presentation/ModuleMap.vue'
import ProjectComposition from '@/components/projects/ProjectComposition.vue'

const overview = shallowRef<OverviewPayload>()
const signals = shallowRef<SignalIndexPayload>()
const reports = shallowRef<MacroReportIndexPayload>()
const coverage = shallowRef<PresentationCoverageSummaryPayload>()
const loadError = ref('')

const signalError = ref('')
const reportError = ref('')

async function loadSignals() {
  signalError.value = ''
  try { signals.value = await loadSignalIndex() }
  catch { signalError.value = '趋势暂时无法读取。' }
}

async function loadReports() {
  reportError.value = ''
  try { reports.value = await loadMacroReportIndex() }
  catch { reportError.value = '最新报告暂时无法读取。' }
}

async function loadPageData() {
  loadError.value = ''
  try { overview.value = await loadOverview() }
  catch { loadError.value = '无法读取项目构成。' }
}

onMounted(() => {
  void loadPageData()
  void loadSignals()
  void loadReports()
  // Optional wording only. The chart catalog remains available without this check.
  void loadPresentationCoverageSummary().then(data => { coverage.value = data }).catch(() => {})
})

const snapshotDate = computed(() => overview.value?.meta.source_snapshot_generated_at ?? overview.value?.meta.generated_at)
const publicReports = computed(() => (reports.value?.reports ?? []).filter((item) => item.report_type !== 'weekly'))
const latestReport = computed<MacroReportIndexPayload['reports'][number] | undefined>(() => publicReports.value[0])
const leadingSignals = computed(() => signals.value?.signals.filter(item => item.evidence_grade !== 'insufficient').slice(0, 5) ?? [])
const percent = (value: number) => new Intl.NumberFormat('zh-CN', { style: 'percent', maximumFractionDigits: 1 }).format(value)
const routes = [
  { icon: 'overview', label: '总体统计', summary: '哪些领域的项目多？', route: '/analytics/overview' },
  { icon: 'month', label: '月度观察', summary: '上个完整月新增了什么？', route: '/analytics/monthly' },
  { icon: 'trends', label: '趋势分析', summary: '哪些方向的占比在变？', route: '/analytics/trends' },
  { icon: 'relations', label: '关系图谱', summary: '哪些需求和技术常一起出现？', route: '/analytics/relationships' },
] as const
</script>

<template>
  <div class="page analytics-home">
    <SectionNav section="analytics" />
    <header class="page-header"><div><h1 class="page-title">数据与趋势</h1><p class="page-lede">想找同类项目，先看领域分布。想知道哪些做法变得更常见，比较不同时期的收录情况。</p></div></header>
    <ModuleMap :modules="routes" label="数据与趋势模块入口" />
    <details class="panel local-tools">
      <summary>本地优先工具，先做网页还是桌面？</summary>
      <div v-for="row in localTasks" :key="row.task">
        <strong>{{ row.zh }}</strong>
        <RouterLink v-for="item in row.links" :key="item.form" :to="item.path" :aria-label="row.zh + ' · ' + item.zh">{{ item.zh }}</RouterLink>
      </div>
      <p>只看已分析的本地优先项目。同一项目可同时提供两端。网页入口也可能需要安装本机服务，请核对项目文档。</p>
    </details>
    <DataLoadErrorNotice v-if="loadError" :message="loadError" @retry="loadPageData" />
    <DataLoadingNotice v-else-if="!overview" message="正在读取项目构成…" />

    <template v-if="overview">
      <TimeScope scope="snapshot" :as-of="snapshotDate" :sample-count="overview.meta.sample_size" :data-updated-at="overview.meta.generated_at" />

      <ProjectComposition :distributions="overview.distributions" />

      <div v-if="!signals">
        <DataLoadErrorNotice v-if="signalError" :message="signalError" @retry="loadSignals" />
        <DataLoadingNotice v-else message="正在读取近期变化…" />
      </div>
      <section v-else>
        <header class="section-heading"><div><h2>近期变化</h2><p>比较近期和此前新收录的项目。点开一条变化，核对比较时段、样本量和代表项目。</p></div><RouterLink class="text-link" to="/analytics/trends">查看全部 {{ signals.total }} 条趋势 →</RouterLink></header>
        <p v-if="!leadingSignals.length">还没有足够的证据判断变化，可以先看项目构成。</p>
        <div class="signal-list">
          <RouterLink v-for="signal in leadingSignals" :key="signal.insight_id" class="signal-row panel" :to="`/analytics/trends/${signal.insight_id}`">
            <div><EvidenceGrade :grade="signal.evidence_grade" /><h3>{{ metricName(signal) }}</h3><p>{{ shareChangeText(signal) }}</p></div>
            <dl><div><dt>此前占比</dt><dd>{{ percent(signal.baseline_share) }}</dd></div><div><dt>近期占比</dt><dd>{{ percent(signal.recent_share) }}</dd></div></dl>
            <strong>查看完整趋势 <span aria-hidden="true">→</span></strong>
          </RouterLink>
        </div>
      </section>

      <div v-if="reportError"><DataLoadErrorNotice :message="reportError" @retry="loadReports" /></div>
      <section v-else-if="latestReport">
        <header class="section-heading"><div><h2>最新综合分析</h2><p>数据与趋势回答“观察到了什么”，报告进一步解释这些观察可能意味着什么。</p></div><RouterLink class="text-link" to="/reports">进入分析报告 →</RouterLink></header>
        <ReportCard :report="latestReport" :version="reports?.data_version" />
      </section>

      <AnalysisPrimer />
      <MeaningBoundary />
      <aside class="coverage panel"><div><h2>{{ coverage?.complete ? '继续核对完整图表与数据' : '探索更多研究结果' }}</h2><p>按主题找图，查看统计口径，下载表格。</p></div><RouterLink class="button" to="/analytics/research/charts">浏览完整研究图表</RouterLink></aside>
    </template>
  </div>
</template>

<style scoped>
.local-tools { padding: 12px 20px; font-size: 14px; }
.local-tools summary { cursor: pointer; font-weight: 650; padding-block: 6px; }
.local-tools div { display: flex; gap: 6px 20px; flex-wrap: wrap; align-items: center; margin-top: 10px; }
.local-tools strong { min-width: 8em; }
.local-tools a { color: var(--blue); padding-block: 8px; }
.local-tools p { color: var(--ink-soft); margin: 10px 0; }
@media (max-width: 600px) { .local-tools strong { width: 100%; } }
.analytics-home { gap: 34px; }
.signal-list { display: grid; gap: 10px; }
.signal-row { display: grid; grid-template-columns: minmax(240px,1fr) minmax(200px,.5fr) auto; gap: 24px; align-items: center; padding: 18px 20px; transition: border-color 160ms ease; }
.signal-row:hover { border-color: var(--blue); }
.signal-row h3 { margin: 4px 0; }
.signal-row p { margin: 0; color: var(--ink-soft); font-size: 13px; }
.signal-row dl { display: grid; grid-template-columns: repeat(2,1fr); gap: 12px; margin: 0; }
.signal-row dt { color: var(--ink-faint); font-size: 13px; }
.signal-row dd { margin: 0; font-family: var(--font-mono); font-size: 13px; font-weight: 700; }
.signal-row > strong { color: var(--blue); font-size: 13px; }
.coverage { display: flex; gap: 24px; align-items: center; justify-content: space-between; padding: 24px; }.coverage h2 { margin-bottom: 5px; }.coverage p:last-child { margin: 0; color: var(--ink-soft); }
@media (max-width: 900px) { .signal-row { grid-template-columns: 1fr; }.signal-row dl { max-width: 520px; } }
@media (max-width: 620px) { .coverage { align-items: flex-start; flex-direction: column; } }
</style>
