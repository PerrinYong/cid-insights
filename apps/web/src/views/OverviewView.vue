<script setup lang="ts">
import { comparisonQuestion, metricName } from '@/content/metric-labels'
import { computed, onMounted, ref } from 'vue'

import DataLoadErrorNotice from '@/components/data/DataLoadErrorNotice.vue'
import DataLoadingNotice from '@/components/data/DataLoadingNotice.vue'
import MeaningBoundary from '@/components/data/MeaningBoundary.vue'
import TimeScope from '@/components/data/TimeScope.vue'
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

const projectQuery = ref('')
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
    const recordError = (error: unknown): void => {
      if (!loadError.value) loadError.value = error instanceof Error ? error.message : '部分数据暂时不可用。'
    }
    void loadSignalIndex().then((payload) => { signals.value = payload }).catch(recordError)
    void loadMacroReportIndex().then((payload) => { reports.value = payload }).catch(recordError)
  } catch (error) {
    loadError.value = error instanceof Error ? error.message : '无法读取总览数据。'
  }
}
onMounted(loadPageData)

const metric = (id: string) => overview.value?.metrics.find((item) => item.metric_id === id)
const snapshotDate = computed(() => overview.value?.meta.source_snapshot_generated_at ?? overview.value?.meta.generated_at)
const latestCompleteMonth = computed(() => {
  if (!overview.value || !snapshotDate.value) return undefined
  const snapshotMonth = snapshotDate.value.slice(0, 7)
  return [...overview.value.monthly_collection].reverse().find((item) => item.month < snapshotMonth)
})
const distribution = (name: string): Distribution | undefined => overview.value?.distributions.find((item) => item.dimension === name)
const topDomain = computed(() => distribution('primary_domain')?.items[0])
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
    <DataLoadingNotice v-if="!overview" message="正在读取当前项目样本…" />

    <template v-if="overview">
      <section class="hero panel">
        <div class="hero__copy">
          <p class="eyebrow">Chinese Independent Developer Insights</p>
          <h1>看见项目，<br />也看见背后的<span>需求与趋势。</span></h1>
          <p>想做一个工具，先看看谁遇到了同样的问题、已有产品怎么解决，以及最近又出现了哪些做法。</p>
          <form class="hero-search" role="search" @submit.prevent="$router.push({ path: '/projects', query: { q: projectQuery.trim() || undefined } })">
            <input v-model="projectQuery" type="search" aria-label="搜索项目库" placeholder="试试翻译、记账、图片压缩" />
            <button class="button button--primary">查找项目</button>
          </form>
          <div class="hero__actions"><RouterLink to="/projects">浏览项目 →</RouterLink><RouterLink to="/analytics">查看数据与趋势 →</RouterLink><RouterLink to="/reports">读报告 →</RouterLink></div>
        </div>
        <dl class="hero__facts">
          <div><dt>当前收录</dt><dd>{{ metric('projects_total')?.value.toLocaleString('zh-CN') }}</dd><dd class="hero__note">个独立开发项目</dd></div>
          <div><dt>开发者</dt><dd>{{ metric('developers_total')?.value.toLocaleString('zh-CN') }}</dd><dd class="hero__note">位公开记录中的开发者</dd></div>
          <div><dt>数据快照</dt><dd class="hero__date">{{ snapshotDate?.slice(0, 10) }}</dd><dd class="hero__note">截至该日的当前样本</dd></div>
          <div><dt>最新完整月份</dt><dd class="hero__date">{{ latestCompleteMonth?.month ?? '尚无' }}</dd><dd class="hero__note">{{ latestCompleteMonth?.count ?? 0 }} 个当月新增收录</dd></div>
        </dl>
      </section>

      <TimeScope scope="snapshot" :as-of="snapshotDate" :sample-count="overview.meta.sample_size" :data-updated-at="overview.meta.generated_at" />

      <section>
        <header class="section-heading"><div><p class="eyebrow">快速入口</p><h2>从你关心的问题开始</h2><p>找同类产品可以从项目库开始。想判断某个方向是否更常见，可以先看数据，再读报告。</p></div></header>
        <ModuleMap :modules="modules" compact />
      </section>

      <section>
        <header class="section-heading"><div><p class="eyebrow">Current snapshot</p><h2>当前样本快照</h2><p>以下结果描述当前收录样本，不代表完整市场总体。</p></div><RouterLink class="text-link" to="/analytics/overview">查看完整总体统计 →</RouterLink></header>
        <div class="snapshot-grid">
          <article class="snapshot-card panel"><span>分析覆盖</span><strong>{{ percent(metric('analysis_coverage')?.value ?? 0) }}</strong><p>{{ overview.meta.analyzed_sample_size.toLocaleString('zh-CN') }} / {{ overview.meta.sample_size.toLocaleString('zh-CN') }} 个项目已形成当前分析。</p></article>
          <article class="snapshot-card panel"><span>最主要领域</span><strong>{{ topDomain ? labelDimensionValue('primary_domain', topDomain.value) : '暂无' }}</strong><p>{{ topDomain?.count.toLocaleString('zh-CN') ?? 0 }} 个项目，占已分析样本 {{ percent(topDomain?.share ?? 0) }}。</p></article>
          <article class="snapshot-card panel"><span>标记为已上线</span><strong>{{ active?.count.toLocaleString('zh-CN') ?? 0 }}</strong><p>占当前项目样本 {{ percent(active?.share ?? 0) }}；状态来自公开记录。</p></article>
          <article class="snapshot-card panel"><span>明确使用 AI</span><strong>{{ aiApplied.count.toLocaleString('zh-CN') }}</strong><p>辅助、核心与 Agent 工作流合计占已分析样本 {{ percent(aiApplied.share) }}。</p></article>
        </div>
      </section>

      <section>
        <header class="section-heading"><div><p class="eyebrow">Key findings</p><h2>关键数据结论</h2><p>从完整分布中精选的当前构成；每一项都可进入完整统计与数据表。</p></div></header>
        <div class="distribution-grid">
          <article v-for="item in keyDistributions" :key="item.dimension" class="distribution-card panel">
            <h3>{{ item.dimension === 'primary_domain' ? '项目领域构成' : item.dimension === 'ai_role' ? 'AI 在产品中的角色' : '名录记录的项目状态' }}</h3>
            <p>截至当前，基于 {{ item.sample_size.toLocaleString('zh-CN') }} 个项目样本。</p>
            <ol><li v-for="entry in item.items.slice(0, 5)" :key="entry.value"><span>{{ labelDimensionValue(item.dimension, entry.value) }}</span><span class="distribution-card__bar"><i :style="{ width: `${entry.share * 100}%` }"></i></span><strong>{{ percent(entry.share) }}</strong></li></ol>
            <RouterLink class="text-link" to="/analytics/overview">查看完整统计与图表 →</RouterLink>
          </article>
        </div>
      </section>

      <section>
        <header class="section-heading"><div><p class="eyebrow">Recent trends</p><h2>近期趋势</h2><p>从 20% 升至 25%，就是增加 5 个百分点。点开趋势可查看比较日期、样本数和项目。</p></div><RouterLink class="text-link" to="/analytics/trends">查看全部趋势 →</RouterLink></header>
        <DataLoadingNotice v-if="!signals" message="趋势信号正在单独加载…" />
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
        <header class="section-heading"><div><p class="eyebrow">Latest reports</p><h2>最新分析报告</h2><p>阅读月度与长期观察：发生了什么，证据支持什么，还有哪些其他解释。</p></div><RouterLink class="text-link" to="/reports">查看全部报告 →</RouterLink></header>
        <DataLoadingNotice v-if="!reports" message="正式报告正在单独加载…" />
        <div v-else-if="publicReports.length" class="report-grid"><ReportCard v-for="report in publicReports" :key="report.report_id" :report="report" /></div>
        <div v-else class="panel empty-block">当前没有可公开的月度、趋势或专题报告。</div>
      </section>

      <section>
        <header class="section-heading"><div><p class="eyebrow">Recently collected</p><h2>最新收录项目</h2><p>“最新收录”表示最近进入当前项目样本，不等于项目最近发布。</p></div><RouterLink class="text-link" to="/projects">浏览完整项目库 →</RouterLink></header>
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
.overview-page { gap: 42px; }
.hero { display: grid; grid-template-columns: minmax(0, 1.25fr) minmax(310px, .75fr); gap: clamp(28px, 4vw, 64px); margin-top: 28px; padding: clamp(28px, 4vw, 56px); border: 1px solid #d5e0f5; background: linear-gradient(120deg, #fff 50%, #eef3ff); }
.hero h1 { max-width: 900px; margin: 0 0 22px; font-size: clamp(38px, 4.3vw, 62px); line-height: 1.22; letter-spacing: -0.045em; }
.hero h1 span { color: var(--blue); }
.hero__copy > p:not(.eyebrow) { max-width: 790px; color: var(--ink-soft); font-size: 18px; }
.hero-search { display: flex; gap: 8px; padding: 6px; border: 1px solid var(--line-strong); border-radius: 12px; background: white; }
.hero-search:focus-within { border-color: var(--blue); box-shadow: 0 0 0 3px var(--blue-soft); }
.hero-search input { flex: 1; min-width: 0; padding: 4px 10px; border: 0; }
.hero-search button { white-space: nowrap; }
.hero__actions { display: flex; gap: 8px 20px; flex-wrap: wrap; margin-top: 15px; color: var(--blue); font-size: 14px; font-weight: 600; }
.hero__facts { display: grid; grid-template-columns: 1fr 1fr; gap: 0; margin: 0; border-top: 1px solid var(--line); border-left: 1px solid var(--line); }
.hero__facts > div { display: grid; align-content: center; min-height: 142px; padding: 18px; border-right: 1px solid var(--line); border-bottom: 1px solid var(--line); }
.hero__facts dt, .snapshot-card span { color: var(--ink-faint); font-size: 13px; }
.hero__facts dd { margin: 4px 0 0; font-family: var(--font-mono); font-size: 32px; font-weight: 800; }
.hero__facts .hero__note { margin: 0; color: var(--ink-faint); font-family: inherit; font-size: 13px; font-weight: 400; }
.hero__facts .hero__date { font-size: 18px; }
.snapshot-grid { display: grid; grid-template-columns: repeat(4, minmax(0,1fr)); gap: 12px; }
.snapshot-card { padding: 20px; }
.snapshot-card strong { display: block; margin: 8px 0; font-size: 29px; }
.snapshot-card p { margin: 0; color: var(--ink-soft); font-size: 13px; }
.distribution-grid { display: grid; grid-template-columns: repeat(3, minmax(0,1fr)); gap: 14px; }
.distribution-card { padding: 22px; }
.distribution-card > p { color: var(--ink-faint); font-size: 13px; }
.distribution-card ol { display: grid; gap: 10px; padding: 0; list-style: none; }
.distribution-card li { display: grid; grid-template-columns: minmax(86px,.8fr) minmax(80px,1fr) 48px; gap: 8px; align-items: center; font-size: 13px; }
.distribution-card__bar { height: 7px; overflow: hidden; border-radius: 99px; background: var(--surface-muted); }
.distribution-card__bar i { display: block; height: 100%; background: var(--blue); }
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
@media (max-width: 1000px) { .hero, .distribution-grid { grid-template-columns: 1fr; } .snapshot-grid { grid-template-columns: 1fr 1fr; } }
@media (max-width: 680px) { .overview-page { gap: 30px; } .hero { grid-template-columns: 1fr; } .hero h1 { font-size: 36px; } .hero__facts { grid-template-columns: 1fr 1fr; } .snapshot-grid, .signal-grid, .report-grid, .latest-projects { grid-template-columns: 1fr; } }
</style>
