<script setup lang="ts">
import { comparisonQuestion, metricName } from '@/content/metric-labels'
import { computed, onMounted, ref } from 'vue'

import DataLoadErrorNotice from '@/components/data/DataLoadErrorNotice.vue'
import DataLoadingNotice from '@/components/data/DataLoadingNotice.vue'
import MeaningBoundary from '@/components/data/MeaningBoundary.vue'
import ModuleMap from '@/components/presentation/ModuleMap.vue'
import ProjectTagGroups from '@/components/projects/ProjectTagGroups.vue'
import ReportCard from '@/components/reports/ReportCard.vue'
import {
  loadMacroReportIndex,
  loadOverview,
  loadSignalIndex,
  type Distribution,
  type MacroReportIndexPayload,
  type OverviewPayload,
  type PresentationModule,
  type SignalIndexPayload,
} from '@/data/serving'
import { labelDimensionValue } from '@/taxonomy/labels'

const overview = ref<OverviewPayload>()
const signals = ref<SignalIndexPayload>()
const reports = ref<MacroReportIndexPayload>()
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
const modules: PresentationModule[] = [
  { module_id: 'overview', label: '总览', route: '/', summary: '认识产品定位，先看当前全貌、近期变化和最新收录。', tasks: ['认识产品', '把握全貌', '发现更新'] },
  { module_id: 'projects', label: '项目库', route: '/projects', summary: '搜索、筛选和比较真实项目，阅读完整产品与技术档案。', tasks: ['找项目', '看标签', '读完整分析'] },
  { module_id: 'analytics', label: '数据与趋势', route: '/analytics', summary: '查看截至当前的样本构成、月度新增和跨月趋势。', tasks: ['看总体', '看月度', '看关系'] },
  { module_id: 'reports', label: '分析报告', route: '/reports', summary: '阅读经过验证的数据意味着什么，以及结论的适用边界。', tasks: ['读结论', '核对证据', '回到项目'] },
]

async function loadPageData(): Promise<void> {
  loadError.value = ''
  try {
    overview.value = await loadOverview()
    void loadSignals()
    void loadReports()
  } catch (error) {
    loadError.value = error instanceof Error ? error.message : '无法读取总览数据。'
  }
}
onMounted(loadPageData)

const metric = (id: string) => overview.value?.metrics.find((item) => item.metric_id === id)
const calendarDate = (date: string) => new Intl.DateTimeFormat('sv-SE', { timeZone: 'Asia/Shanghai' }).format(new Date(date))
const snapshotDate = computed(() => overview.value?.meta.source_snapshot_generated_at ?? overview.value?.meta.generated_at)
const latestCompleteMonth = computed(() => {
  if (!overview.value || !snapshotDate.value) return undefined
  const snapshotMonth = calendarDate(snapshotDate.value).slice(0, 7)
  return [...overview.value.monthly_collection].reverse().find((item) => item.month < snapshotMonth)
})
const distribution = (name: string): Distribution | undefined => overview.value?.distributions.find((item) => item.dimension === name)
const domains = computed(() => distribution('primary_domain'))
const topDomain = computed(() => domains.value?.items[0])
const active = computed(() => distribution('status')?.items.find((item) => item.value === 'active'))
const aiApplied = computed(() => {
  const items = distribution('ai_role')?.items ?? []
  const selected = items.filter((item) => ['assistive', 'core', 'agentic'].includes(item.value))
  return { count: selected.reduce((sum, item) => sum + item.count, 0), share: selected.reduce((sum, item) => sum + item.share, 0) }
})
const keyDistributions = computed(() => [distribution('primary_domain'), distribution('ai_role'), distribution('status')].filter((item): item is Distribution => Boolean(item)))
const leadingSignals = computed(() => (signals.value?.signals ?? []).filter((item) => item.evidence_grade !== 'insufficient').slice(0, 4))
const publicReports = computed(() => {
  const items = (reports.value?.reports ?? []).filter((item) => item.report_type !== 'weekly')
  const latestMonthly = items.find((item) => item.report_type === 'monthly')
  const latestTrend = items.find((item) => item.report_type === 'trend')
  return [latestMonthly, latestTrend].filter((item): item is MacroReportIndexPayload['reports'][number] => Boolean(item))
})
const latestProjects = computed(() => overview.value?.latest_projects.slice(0, 8) ?? [])
const percent = (value: number) => new Intl.NumberFormat('zh-CN', { style: 'percent', maximumFractionDigits: 1 }).format(value)
const points = (value: number) => `${value > 0 ? '+' : ''}${value.toFixed(1)} 个百分点`
</script>

<template>
  <div class="page overview-page">
    <DataLoadErrorNotice v-if="loadError && !overview" :message="loadError" @retry="loadPageData" />
    <DataLoadingNotice v-else-if="!overview" message="正在读取当前项目样本…" />

    <template v-if="overview">
      <section class="hero">
        <div class="hero__copy">
          <h1>项目总览</h1>
          <p>查看中国独立开发者的项目分布与需求变化。</p>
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
          <input v-model="projectQuery" type="search" aria-label="搜索项目库" placeholder="搜索项目、需求或技术" />
          <button class="button button--primary">查找项目</button>
        </form>
      </section>

      <aside aria-label="时间和样本范围">
        <dl class="hero__facts">
          <div><dt>收录项目</dt><dd>{{ overview.meta.sample_size.toLocaleString('zh-CN') }}</dd></div>
          <div><dt>开发者</dt><dd>{{ metric('developers_total')?.value.toLocaleString('zh-CN') ?? '暂无' }}</dd></div>
          <div><dt>{{ latestCompleteMonth?.month }} 新增收录</dt><dd>{{ latestCompleteMonth?.count ?? '暂无' }}</dd></div>
          <div><dt>名录更新日期</dt><dd>{{ snapshotDate ? calendarDate(snapshotDate) : '暂无' }}</dd></div>
        </dl>
      </aside>

      <section>
        <header class="section-heading"><div><h2>项目构成</h2><p>按项目占比排序，每组最多展示五项。</p></div><RouterLink class="text-link" to="/analytics/overview">完整统计与图表 →</RouterLink></header>
        <div class="distribution-grid">
          <article v-for="item in keyDistributions" :key="item.dimension" class="distribution-card panel">
            <h3>{{ item.dimension === 'primary_domain' ? '主要领域' : item.dimension === 'ai_role' ? 'AI 在产品中的角色' : '项目状态' }}</h3>
            <p>样本 {{ item.sample_size.toLocaleString('zh-CN') }} 个项目</p>
            <ol><li v-for="entry in item.items.slice(0, 5)" :key="entry.value"><span>{{ labelDimensionValue(item.dimension, entry.value) }}</span><span class="distribution-card__bar"><i :style="{ width: `${entry.share * 100}%` }"></i></span><strong>{{ percent(entry.share) }}</strong></li></ol>
          </article>
        </div>
      </section>

      <section>
        <header class="section-heading"><div><h2>当前样本快照</h2><p>数据更新于 {{ calendarDate(overview.meta.generated_at) }}，仅描述收录样本，不能代表整个市场。</p></div></header>
        <div class="snapshot-grid">
          <article class="snapshot-card panel"><span>分析覆盖</span><strong>{{ percent(metric('analysis_coverage')?.value ?? 0) }}</strong><p>{{ overview.meta.analyzed_sample_size.toLocaleString('zh-CN') }} / {{ overview.meta.sample_size.toLocaleString('zh-CN') }} 个项目已形成当前分析。</p></article>
          <article class="snapshot-card panel"><span>最主要领域</span><strong>{{ topDomain ? labelDimensionValue('primary_domain', topDomain.value) : '暂无' }}</strong><p>{{ topDomain?.count.toLocaleString('zh-CN') ?? 0 }} 个项目，占已分析样本 {{ percent(topDomain?.share ?? 0) }}。</p></article>
          <article class="snapshot-card panel"><span>标记为已上线</span><strong>{{ active?.count.toLocaleString('zh-CN') ?? 0 }}</strong><p>占当前项目样本 {{ percent(active?.share ?? 0) }}；状态来自公开记录。</p></article>
          <article class="snapshot-card panel"><span>明确使用 AI</span><strong>{{ aiApplied.count.toLocaleString('zh-CN') }}</strong><p>辅助、核心与 Agent 工作流合计占已分析样本 {{ percent(aiApplied.share) }}。</p></article>
        </div>
      </section>

      <section>
        <header class="section-heading"><div><h2>近期趋势</h2><p>从 20% 升至 25%，就是增加 5 个百分点。点开趋势可查看比较日期、样本数和项目。</p></div><RouterLink class="text-link" to="/analytics/trends">查看全部趋势 →</RouterLink></header>
        <DataLoadErrorNotice v-if="signalError" :message="signalError" @retry="loadSignals" />
        <DataLoadingNotice v-else-if="!signals" message="趋势信号正在单独加载…" />
        <div v-else-if="leadingSignals.length" class="signal-grid">
          <RouterLink v-for="signal in leadingSignals" :key="signal.insight_id" class="signal-card panel" :to="`/analytics/trends/${signal.insight_id}`">
            <div><span>{{ signal.evidence_grade === 'strong' ? '强证据' : signal.evidence_grade === 'moderate' ? '中等证据' : '观察信号' }}</span><strong>{{ signal.direction === 'increasing' ? '↑' : signal.direction === 'decreasing' ? '↓' : '→' }} {{ points(signal.share_change_pp) }}</strong></div>
            <h3>{{ metricName(signal) }}</h3><p>{{ comparisonQuestion(signal.metric_id) }}</p>
            <dl><div><dt>近期占比</dt><dd>{{ percent(signal.recent_share) }}</dd></div><div><dt>此前占比</dt><dd>{{ percent(signal.baseline_share) }}</dd></div></dl>
            <small>代表项目：{{ signal.representative_projects.slice(0, 3).map((item) => item.project_name).join('、') || '暂无公开项目' }}</small>
            <b>查看完整趋势 <span aria-hidden="true">→</span></b>
          </RouterLink>
        </div>
        <div v-else class="panel empty-block">当前没有通过公开门槛的趋势信号。</div>
      </section>

      <MeaningBoundary />

      <section>
        <header class="section-heading"><div><h2>从你关心的问题开始</h2></div></header>
        <ModuleMap :modules="modules" compact />
      </section>

      <section>
        <header class="section-heading"><div><h2>最新分析报告</h2><p>阅读月度与长期观察：发生了什么，证据支持什么，还有哪些其他解释。</p></div><RouterLink class="text-link" to="/reports">查看全部报告 →</RouterLink></header>
        <DataLoadErrorNotice v-if="reportError" :message="reportError" @retry="loadReports" />
        <DataLoadingNotice v-else-if="!reports" message="正式报告正在单独加载…" />
        <div v-else-if="publicReports.length" class="report-grid"><ReportCard v-for="report in publicReports" :key="report.report_id" :report="report" /></div>
        <div v-else class="panel empty-block">当前没有可公开的月度、趋势或专题报告。</div>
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
.overview-page { gap: clamp(32px, 3vw, 42px); }
.hero {
  display: grid;
  grid-template-columns: 1.25fr minmax(390px, 1fr);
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
.hero__facts dt, .snapshot-card span { color: var(--ink-faint); font-size: 13px; }
.hero__facts dd { margin: 7px 0 0; font: 600 clamp(22px, 2vw, 30px)/1.3 var(--font-sans); font-variant-numeric: tabular-nums; letter-spacing: -.025em; }
.snapshot-grid { display: grid; grid-template-columns: repeat(4, minmax(0,1fr)); gap: 12px; }
.snapshot-card { padding: 16px 18px; border: 0; border-radius: 0; border-left: 2px solid var(--line-strong); background: transparent; }
.snapshot-card strong { display: block; margin: 8px 0; font-size: 24px; }
.snapshot-card p { margin: 0; color: var(--ink-soft); font-size: 13px; }
.distribution-grid { display: grid; grid-template-columns: repeat(3, minmax(0,1fr)); gap: 14px; }
.distribution-card { padding: 20px 24px; }
.distribution-card h3 { margin-bottom: 4px; font-size: 16px; font-weight: 600; }
.distribution-card strong { text-align: right; font-variant-numeric: tabular-nums; font-weight: 500; }
.section-heading h2 { font-size: 22px; }
.section-heading p, .section-heading a { font-size: 14px; }
.distribution-card > p { color: var(--ink-faint); font-size: 13px; }
.distribution-card ol { display: grid; gap: 14px; padding: 0; margin: 20px 0 4px; list-style: none; }
.distribution-card li { display: grid; grid-template-columns: minmax(86px,.8fr) minmax(80px,1fr) 48px; gap: 8px; align-items: center; font-size: 14px; }
.distribution-card__bar { height: 6px; overflow: hidden; border-radius: 2px; background: var(--surface-muted); }
.distribution-card__bar i { display: block; height: 100%; background: var(--accent); }
.signal-grid, .report-grid { display: grid; grid-template-columns: repeat(2, minmax(0,1fr)); gap: 14px; }
.signal-card { display: grid; gap: 12px; padding: 22px; transition: border-color 160ms ease, transform 160ms ease; }
.signal-card:hover { border-color: var(--blue); transform: translateY(-2px); }
.signal-card > div:first-child, .latest-project__meta { display: flex; gap: 12px; justify-content: space-between; color: var(--ink-faint); font-size: 13px; }
.signal-card > div:first-child span { color: var(--blue); font-weight: 700; }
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
  .distribution-grid { grid-template-columns: 1fr; }
  .snapshot-grid { grid-template-columns: 1fr 1fr; }
}
@media (max-width: 820px) {
  .hero__facts { grid-template-columns: 1fr 1fr; row-gap: 20px; }
  .hero__facts > div:nth-child(odd) { border-left: 0; }
  .hero__facts > div { padding-left: 14px; }
  .hero__facts dd { font-size: clamp(18px, 5vw, 22px); }
}
@media (max-width: 680px) {
  .overview-page { gap: 26px; }
  .snapshot-grid, .signal-grid, .report-grid, .latest-projects { grid-template-columns: 1fr; }
  .hero h1 { font-size: clamp(24px, 7vw, 30px); text-wrap: wrap; }
  .hero__copy p { font-size: 15px; text-wrap: balance; }
  .hero-search { display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: 8px; padding: 0; background: transparent; border: none; box-shadow: none; }
  .hero-search select { grid-column: 1 / -1; max-width: none; width: 100%; }
  .hero-search input, .hero-search select, .hero-search select + input {
    margin: 0; height: 44px; border: 1px solid var(--line-strong); border-radius: var(--radius-sm);
  }
  .hero-search button { padding-inline: 12px; }
  .section-heading { gap: 8px; }
  .distribution-card { padding: 18px; }
  .distribution-card li { grid-template-columns: minmax(80px, 1fr) 1fr 45px; }
}
</style>
