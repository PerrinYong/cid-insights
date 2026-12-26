<script setup lang="ts">
import { comparisonQuestion, metricName } from '@/content/metric-labels'
import { computed, onMounted, ref } from 'vue'

import DataLoadErrorNotice from '@/components/data/DataLoadErrorNotice.vue'
import DataLoadingNotice from '@/components/data/DataLoadingNotice.vue'
import MeaningBoundary from '@/components/data/MeaningBoundary.vue'
import TimeScope from '@/components/data/TimeScope.vue'
import SectionNav from '@/components/layout/SectionNav.vue'
import AnalysisPrimer from '@/components/presentation/AnalysisPrimer.vue'
import ReportCard from '@/components/reports/ReportCard.vue'
import {
  loadMacroReportIndex,
  loadMatrixIndex,
  loadOverview,
  loadPresentationCoverageSummary,
  loadSignalIndex,
  type MacroReportIndexPayload,
  type MatrixIndexPayload,
  type OverviewPayload,
  type PresentationCoverageSummaryPayload,
  type SignalIndexPayload,
} from '@/data/serving'
import { labelDimensionValue } from '@/taxonomy/labels'

const overview = ref<OverviewPayload>()
const signals = ref<SignalIndexPayload>()
const matrices = ref<MatrixIndexPayload>()
const reports = ref<MacroReportIndexPayload>()
const coverage = ref<PresentationCoverageSummaryPayload>()
const loadError = ref('')

async function loadPageData(): Promise<void> {
  loadError.value = ''
  try {
    ;[overview.value, signals.value, matrices.value, reports.value, coverage.value] = await Promise.all([
      loadOverview(), loadSignalIndex(), loadMatrixIndex(), loadMacroReportIndex(), loadPresentationCoverageSummary(),
    ])
  } catch (error) {
    loadError.value = error instanceof Error ? error.message : '无法读取数据与趋势。'
  }
}
onMounted(loadPageData)

const snapshotDate = computed(() => overview.value?.meta.source_snapshot_generated_at ?? overview.value?.meta.generated_at)
const latestCompleteMonth = computed(() => {
  if (!overview.value || !snapshotDate.value) return undefined
  const currentMonth = snapshotDate.value.slice(0, 7)
  return [...overview.value.monthly_collection].reverse().find((item) => item.month < currentMonth)
})
const publicReports = computed(() => (reports.value?.reports ?? []).filter((item) => item.report_type !== 'weekly'))
const latestReport = computed<MacroReportIndexPayload['reports'][number] | undefined>(() => publicReports.value[0])
const leadingSignals = computed(() => signals.value?.signals.slice(0, 5) ?? [])
const metric = (id: string) => overview.value?.metrics.find((item) => item.metric_id === id)
const percent = (value: number) => new Intl.NumberFormat('zh-CN', { style: 'percent', maximumFractionDigits: 1 }).format(value)
const routes = [
  { name: '总体统计', summary: '截至当前，项目样本主要集中在哪些方向？', action: '查看完整统计', to: '/analytics/overview', tone: 'blue' },
  { name: '月度观察', summary: '最新完整月份收录了什么，构成有什么不同？', action: '查看月度观察', to: '/analytics/monthly', tone: 'gold' },
  { name: '趋势分析', summary: '哪些方向持续增长、减弱或发生结构变化？', action: '查看趋势信号', to: '/analytics/trends', tone: 'ink' },
  { name: '关系图谱', summary: '哪些用户、任务、产品和技术经常共同出现？', action: '探索关系图谱', to: '/analytics/relationships', tone: 'olive' },
]
</script>

<template>
  <div class="page analytics-home">
    <SectionNav section="analytics" />
    <header class="page-header"><div><p class="eyebrow">Data & trends</p><h1 class="page-title">数据与趋势</h1><p class="page-lede">先看项目解决了什么问题，再比较最近收录的项目有哪些不同。每个数字都可以回到相应的样本范围。</p></div></header>
    <DataLoadErrorNotice v-if="loadError" :message="loadError" @retry="loadPageData" />
    <DataLoadingNotice v-else-if="!overview || !signals || !matrices || !reports" message="正在组织当前统计、趋势和报告…" />

    <template v-if="overview && signals && matrices && reports">
      <TimeScope scope="snapshot" :as-of="snapshotDate" :sample-count="overview.meta.sample_size" :data-updated-at="overview.meta.generated_at" />

      <section>
        <header class="section-heading"><div><p class="eyebrow">Explore</p><h2>你想了解什么？</h2><p>选一个问题，查看统计和对应的项目。</p></div></header>
        <nav class="analytics-routes" aria-label="数据与趋势模块入口">
          <RouterLink v-for="item in routes" :key="item.to" :class="`analytics-route analytics-route--${item.tone} panel`" :to="item.to">
            <span aria-hidden="true"></span><div><h3>{{ item.name }}</h3><p>{{ item.summary }}</p><strong>{{ item.action }} <span aria-hidden="true">→</span></strong></div>
          </RouterLink>
        </nav>
      </section>

      <section class="analytics-lead panel">
        <div><p class="eyebrow">Current data</p><h2>先看当前样本，再看变化</h2><p>当前共有 {{ overview.meta.sample_size.toLocaleString('zh-CN') }} 个项目样本；{{ overview.meta.analyzed_sample_size.toLocaleString('zh-CN') }} 个已完成当前标准的产品与技术分析。最新完整月份为 {{ latestCompleteMonth?.month ?? '尚无' }}，当月新增收录 {{ latestCompleteMonth?.count ?? 0 }} 个项目。</p></div>
        <dl>
          <div><dt>项目样本</dt><dd>{{ metric('projects_total')?.value.toLocaleString('zh-CN') }}</dd></div>
          <div><dt>开发者</dt><dd>{{ metric('developers_total')?.value.toLocaleString('zh-CN') }}</dd></div>
          <div><dt>公开趋势信号</dt><dd>{{ signals.total.toLocaleString('zh-CN') }}</dd></div>
          <div><dt>关系矩阵</dt><dd>{{ matrices.total.toLocaleString('zh-CN') }}</dd></div>
        </dl>
      </section>

      <AnalysisPrimer />
      <section>
        <header class="section-heading"><div><p class="eyebrow">Main composition</p><h2>主要构成</h2><p>截至当前的三个直观分布，完整图表和表格在总体统计页。</p></div><RouterLink class="text-link" to="/analytics/overview">查看完整总体统计 →</RouterLink></header>
        <div class="composition-grid">
          <article v-for="distribution in overview.distributions.filter((item) => ['primary_domain','ai_role','status'].includes(item.dimension))" :key="distribution.dimension" class="composition panel">
            <h3>{{ distribution.dimension === 'primary_domain' ? '项目领域' : distribution.dimension === 'ai_role' ? 'AI 角色' : '项目状态' }}</h3>
            <ol><li v-for="item in distribution.items.slice(0, 5)" :key="item.value"><span>{{ labelDimensionValue(distribution.dimension, item.value) }}</span><i><b :style="{ width: `${item.share * 100}%` }"></b></i><strong>{{ percent(item.share) }}</strong></li></ol>
          </article>
        </div>
      </section>

      <section>
        <header class="section-heading"><div><p class="eyebrow">Published signals</p><h2>重要趋势</h2><p>比较近期和此前新收录的项目。每条趋势都标明比较时段、占比变化和证据强弱。</p></div><RouterLink class="text-link" to="/analytics/trends">查看全部 {{ signals.total }} 条趋势 →</RouterLink></header>
        <div class="signal-list">
          <RouterLink v-for="signal in leadingSignals" :key="signal.insight_id" class="signal-row panel" :to="`/analytics/trends/${signal.insight_id}`">
            <div><span>{{ signal.evidence_grade === 'strong' ? '强证据' : signal.evidence_grade === 'moderate' ? '中等证据' : '观察信号' }}</span><h3>{{ metricName(signal) }}</h3><p>{{ comparisonQuestion(signal.metric_id) }}</p></div>
            <dl><div><dt>当前</dt><dd>{{ percent(signal.recent_share) }}</dd></div><div><dt>对照</dt><dd>{{ percent(signal.baseline_share) }}</dd></div><div><dt>变化</dt><dd>{{ signal.share_change_pp > 0 ? '+' : '' }}{{ signal.share_change_pp.toFixed(1) }} 个百分点</dd></div></dl>
            <strong>查看完整趋势 <span aria-hidden="true">→</span></strong>
          </RouterLink>
        </div>
      </section>

      <section v-if="latestReport">
        <header class="section-heading"><div><p class="eyebrow">Latest report</p><h2>最新综合分析</h2><p>数据与趋势回答“观察到了什么”，报告进一步解释这些观察可能意味着什么。</p></div><RouterLink class="text-link" to="/reports">进入分析报告 →</RouterLink></header>
        <ReportCard :report="latestReport" />
      </section>

      <MeaningBoundary />



      <aside class="coverage panel"><div><p class="eyebrow">Results coverage</p><h2>{{ coverage?.complete ? '继续核对完整图表与数据' : '探索更多研究结果' }}</h2><p>查看图表背后的数值、统计口径和对应项目。默认页面展示重点，完整数据入口供进一步核对。</p></div><RouterLink class="button" to="/analytics/research/charts">浏览完整研究图表</RouterLink></aside>
    </template>
  </div>
</template>

<style scoped>
.analytics-home { gap: 34px; }
.analytics-lead { display: grid; grid-template-columns: 1.1fr .9fr; gap: 36px; padding: clamp(24px,4vw,44px); border-top: 3px solid var(--blue); }
.analytics-lead h2 { font-size: 34px; }
.analytics-lead > div > p:last-child { color: var(--ink-soft); font-size: 16px; }
.analytics-lead dl { display: grid; grid-template-columns: 1fr 1fr; margin: 0; border-top: 1px solid var(--line); border-left: 1px solid var(--line); }
.analytics-lead dl div { padding: 16px; border-right: 1px solid var(--line); border-bottom: 1px solid var(--line); }
.analytics-lead dt { color: var(--ink-faint); font-size: 13px; }
.analytics-lead dd { margin: 3px 0 0; font-family: var(--font-mono); font-size: 26px; font-weight: 800; }
.composition-grid { display: grid; grid-template-columns: repeat(3,minmax(0,1fr)); gap: 12px; }
.composition { padding: 20px; }
.composition ol { display: grid; gap: 10px; padding: 0; list-style: none; }
.composition li { display: grid; grid-template-columns: minmax(80px,.9fr) 1fr 48px; gap: 8px; align-items: center; font-size: 13px; }
.composition i { height: 7px; overflow: hidden; border-radius: 99px; background: var(--surface-muted); }
.composition b { display: block; height: 100%; background: var(--blue); }
.signal-list { display: grid; gap: 10px; }
.signal-row { display: grid; grid-template-columns: minmax(240px,1fr) minmax(300px,.8fr) auto; gap: 24px; align-items: center; padding: 18px 20px; transition: border-color 160ms ease; }
.signal-row:hover { border-color: var(--blue); }
.signal-row h3 { margin: 4px 0; }
.signal-row p { margin: 0; color: var(--ink-soft); font-size: 13px; }
.signal-row > div > span { color: var(--blue); font-size: 13px; font-weight: 700; }
.signal-row dl { display: grid; grid-template-columns: repeat(3,1fr); gap: 12px; margin: 0; }
.signal-row dt { color: var(--ink-faint); font-size: 13px; }
.signal-row dd { margin: 0; font-family: var(--font-mono); font-size: 13px; font-weight: 700; }
.signal-row > strong { color: var(--blue); font-size: 13px; }
.analytics-routes { display: grid; grid-template-columns: repeat(2,minmax(0,1fr)); gap: 12px; }
.analytics-route { display: grid; grid-template-columns: 10px 1fr; gap: 16px; min-height: 180px; padding: 23px; transition: transform 160ms ease, border-color 160ms ease; }
.analytics-route:hover { border-color: var(--blue); transform: translateY(-2px); }
.analytics-route > span { width: 8px; height: 42px; border-radius: 99px; background: var(--blue); }
.analytics-route--gold > span { background: var(--gold); }.analytics-route--ink > span { background: var(--ink); }.analytics-route--olive > span { background: var(--olive); }
.analytics-route h3 { margin: 0; font-size: 23px; }.analytics-route p { color: var(--ink-soft); }.analytics-route strong { color: var(--blue); font-size: 13px; }
.coverage { display: flex; gap: 24px; align-items: center; justify-content: space-between; padding: 24px; }.coverage h2 { margin-bottom: 5px; }.coverage p:last-child { margin: 0; color: var(--ink-soft); }
@media (max-width: 900px) { .analytics-lead, .signal-row { grid-template-columns: 1fr; }.composition-grid { grid-template-columns: 1fr; }.signal-row dl { max-width: 520px; } }
@media (max-width: 620px) { .analytics-routes { grid-template-columns: 1fr; }.coverage { align-items: flex-start; flex-direction: column; } }
</style>
