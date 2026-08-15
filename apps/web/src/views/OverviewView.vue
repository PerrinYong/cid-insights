<script setup lang="ts">
import type { EChartsCoreOption } from 'echarts/core'
import { computed, defineAsyncComponent, onMounted, ref } from 'vue'

import DataLoadErrorNotice from '@/components/data/DataLoadErrorNotice.vue'
import DataLoadingNotice from '@/components/data/DataLoadingNotice.vue'
import DataScopeNotice from '@/components/data/DataScopeNotice.vue'
import MetricCard from '@/components/data/MetricCard.vue'
import ProjectCard from '@/components/projects/ProjectCard.vue'
import ModuleMap from '@/components/presentation/ModuleMap.vue'
import ReadingGuide from '@/components/presentation/ReadingGuide.vue'
import {
  loadOverviewAnalytics,
  loadOverview,
  loadPresentation,
  loadReports,
  toOverviewMetric,
  toProjectSummary,
  type AnalyticsPayload,
  type CrossTabCell,
  type OverviewPayload,
  type PresentationPayload,
  type ReportsPayload,
} from '@/data/serving'
import { labelDimensionValue } from '@/taxonomy/labels'

const ChartPanel = defineAsyncComponent(() => import('@/components/charts/ChartPanel.vue'))

const overview = ref<OverviewPayload>()
const analytics = ref<AnalyticsPayload>()
const reports = ref<ReportsPayload>()
const presentation = ref<PresentationPayload>()
const loadError = ref('')
const analyticsLoadError = ref('')
const reportsLoadError = ref('')
const analyticsLoading = ref(false)
const reportsLoading = ref(false)

async function loadAnalyticsSection(): Promise<void> {
  analyticsLoading.value = true
  analyticsLoadError.value = ''
  try {
    analytics.value = await loadOverviewAnalytics()
  } catch (error) {
    analyticsLoadError.value = error instanceof Error ? error.message : '聚合观察暂时不可用。'
  } finally {
    analyticsLoading.value = false
  }
}

async function loadReportsSection(): Promise<void> {
  reportsLoading.value = true
  reportsLoadError.value = ''
  try {
    reports.value = await loadReports()
  } catch (error) {
    reportsLoadError.value = error instanceof Error ? error.message : '报告暂时不可用。'
  } finally {
    reportsLoading.value = false
  }
}

async function loadPageData(): Promise<void> {
  loadError.value = ''
  overview.value = undefined
  analytics.value = undefined
  reports.value = undefined
  presentation.value = undefined
  try {
    ;[overview.value, presentation.value] = await Promise.all([
      loadOverview(),
      loadPresentation(),
    ])
  } catch (error) {
    loadError.value = error instanceof Error ? error.message : '无法读取发布数据。'
    return
  }
  void loadAnalyticsSection()
  void loadReportsSection()
}

onMounted(loadPageData)

const metrics = computed(() => overview.value?.metrics.map(toOverviewMetric) ?? [])
const highlightedProjects = computed(
  () => overview.value?.highlighted_analyses.map(toProjectSummary) ?? [],
)
const latestReport = computed(() => reports.value?.reports[0])
const publishedUserTaskCells = computed<CrossTabCell[]>(
  () =>
    analytics.value?.matrices
      .find((matrix) => matrix.matrix_id === 'target_user__primary_jtbd')
      ?.cells.filter((cell) => cell.eligible_for_insight) ?? [],
)
const recentCollectionRows = computed(() =>
  (overview.value?.monthly_collection.slice(-24) ?? []).map((point) => ({
    month: point.month,
    count: point.count,
  })),
)
const sourceBoardDistribution = computed(() =>
  overview.value?.distributions.find((item) => item.dimension === 'source_board'),
)
const sourceBoardRows = computed(() => {
  return (sourceBoardDistribution.value?.items ?? []).map((item) => ({
    board: item.label,
    count: item.count,
  }))
})

const collectionColumns = [
  { key: 'month', label: '收录月份' },
  { key: 'count', label: '项目数' },
]
const sourceBoardColumns = [
  { key: 'board', label: '来源板面' },
  { key: 'count', label: '项目数' },
]

const axisStyle = {
  axisLine: { lineStyle: { color: '#bbb9b0' } },
  axisTick: { show: false },
  axisLabel: { color: '#79837f', fontSize: 11 },
}

const trendOption = computed<EChartsCoreOption>(() => {
  const points = overview.value?.monthly_collection.slice(-24) ?? []
  return {
    aria: {
      show: true,
      description: '按上游收录月份展示最近二十四个月的项目数量。',
    },
    tooltip: { trigger: 'axis', valueFormatter: (value: unknown) => `${value} 个项目` },
    grid: { top: 34, right: 30, bottom: 42, left: 48 },
    xAxis: {
      type: 'category',
      data: points.map((point) => point.month),
      boundaryGap: false,
      ...axisStyle,
    },
    yAxis: {
      type: 'value',
      min: 0,
      splitLine: { lineStyle: { color: '#e7e4dc' } },
      ...axisStyle,
    },
    series: [
      {
        name: '项目收录',
        type: 'line',
        data: points.map((point) => point.count),
        showSymbol: false,
        lineStyle: { color: '#2359c4', width: 2.5 },
        itemStyle: { color: '#2359c4' },
        areaStyle: { color: 'rgba(35,89,196,.08)' },
      },
    ],
  }
})

const sourceBoardOption = computed<EChartsCoreOption>(() => {
  const distribution = overview.value?.distributions.find(
    (item) => item.dimension === 'source_board',
  )
  const items = distribution?.items ?? []
  return {
    aria: { show: true, description: '按来源板面展示去重项目数量。' },
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
    grid: { top: 24, right: 48, bottom: 34, left: 92 },
    xAxis: {
      type: 'value',
      splitLine: { lineStyle: { color: '#e7e4dc' } },
      ...axisStyle,
    },
    yAxis: {
      type: 'category',
      inverse: true,
      data: items.map((item) => item.label),
      ...axisStyle,
    },
    series: [
      {
        type: 'bar',
        data: items.map((item) => item.count),
        barWidth: 14,
        itemStyle: { color: '#2359c4', borderRadius: [0, 3, 3, 0] },
        label: {
          show: true,
          position: 'right',
          color: '#17201f',
          fontFamily: 'monospace',
          fontSize: 11,
        },
      },
    ],
  }
})
</script>

<template>
  <div class="page overview">
    <DataLoadErrorNotice
      v-if="loadError"
      :message="loadError"
      @retry="loadPageData"
    />
    <DataLoadingNotice v-else-if="!overview" message="正在读取发布数据…" />
    <DataScopeNotice v-else :meta="overview.meta" />

    <section class="hero">
      <div class="hero__copy">
        <p class="eyebrow">Chinese Independent Developer Insights</p>
        <h1>
          <span>看见项目，也看见</span>
          <span class="hero__continuation">
            项目背后的需求与<span class="hero__nowrap">趋势。</span>
          </span>
        </h1>
        <p>把公开项目资料转化为可追踪、可比较、可用于行动的产品与技术洞察。</p>
        <div class="hero__actions">
          <RouterLink class="button button--primary" to="/projects">浏览项目库</RouterLink>
          <RouterLink class="button" to="/data">了解数据方法</RouterLink>
        </div>
      </div>
      <aside class="signal">
        <span class="signal__index">01 / 当前可信边界</span>
        <p class="signal__label">先建立证据资产，再发布聚合结论</p>
        <h2>首批聚合观察已经发布，生态趋势仍需更多项目分析。</h2>
        <p class="signal__evidence">
          当前 <strong>{{ overview?.meta.analyzed_sample_size ?? 0 }}</strong> 个项目完成
          Agent 研究与自动质量审查；领域与 AI 分布不会被包装成全量结论。
        </p>
        <div class="signal__footer">
          <span>Schema 2.0 · Taxonomy {{ overview?.meta.taxonomy_version ?? '—' }}</span>
          <RouterLink to="/data">查看限制 →</RouterLink>
        </div>
      </aside>
    </section>

    <section v-if="presentation" class="overview-map">
      <div class="section-heading"><div><p class="eyebrow">Start here</p><h2>这个网站包含什么</h2><p>从上到下先建立全局认识，也可以直接进入与你的问题最相关的模块。</p></div></div>
      <ModuleMap :modules="presentation.modules" compact />
      <ReadingGuide :levels="presentation.reading_levels" />
    </section>

    <section v-if="metrics.length" aria-label="数据概览" class="metrics-strip">
      <MetricCard v-for="metric in metrics" :key="metric.label" :metric="metric" />
    </section>

    <section>
      <div class="section-heading">
        <div>
          <p class="eyebrow">Agent research</p>
          <h2>已经完成证据审查的项目</h2>
          <p>每个项目保留事实、推断、来源、固定仓库版本和未知信息。</p>
        </div>
        <RouterLink class="text-link" :to="{ path: '/projects', query: { analysis: 'approved' } }">查看全部已分析项目 →</RouterLink>
      </div>
      <div v-if="highlightedProjects.length" class="project-grid">
        <ProjectCard
          v-for="project in highlightedProjects"
          :key="project.id"
          :project="project"
        />
      </div>
      <div v-else class="empty-panel panel">尚无通过质量审查的项目分析。</div>
    </section>

    <section>
      <div class="section-heading">
        <div>
          <p class="eyebrow">Collection structure</p>
          <h2>上游收录样本的时间与来源结构</h2>
          <p>这些图只描述收录记录，不等同于项目发布日期或完整市场规模。</p>
        </div>
      </div>
      <div class="chart-grid">
        <ChartPanel
          class="span-7"
          title="每月项目收录量"
          :subtitle="`最近 24 个月 · 全量去重项目 n=${overview?.meta.sample_size ?? 0}`"
          :option="trendOption"
          :data-columns="collectionColumns"
          :data-rows="recentCollectionRows"
          :download-name="`cid-insights-monthly-collection-${overview?.meta.data_version ?? 'current'}.csv`"
        />
        <ChartPanel
          class="span-5"
          title="来源板面构成"
          :subtitle="`项目—板面归属 n=${sourceBoardDistribution?.sample_size ?? 0} · 项目可跨板面`"
          :option="sourceBoardOption"
          :data-columns="sourceBoardColumns"
          :data-rows="sourceBoardRows"
          :download-name="`cid-insights-source-boards-${overview?.meta.data_version ?? 'current'}.csv`"
          note="多值构成 · 同一项目可能出现在多个来源板面"
        />
      </div>
    </section>

    <DataLoadErrorNotice
      v-if="analyticsLoadError"
      :message="analyticsLoadError"
      @retry="loadAnalyticsSection"
    />
    <DataLoadErrorNotice
      v-if="reportsLoadError"
      :message="reportsLoadError"
      @retry="loadReportsSection"
    />

    <section v-if="analyticsLoading || reportsLoading" aria-label="聚合观察正在准备">
      <DataLoadingNotice message="聚合观察与报告正在准备" />
    </section>

    <section v-else-if="publishedUserTaskCells.length || latestReport">
      <div class="section-heading">
        <div>
          <p class="eyebrow">Evidence-qualified insights</p>
          <h2>已达到门槛的聚合观察</h2>
          <p>所有数字由正式分析资产确定性计算，并保留项目下钻和样本限制。</p>
        </div>
          <RouterLink class="text-link" to="/data">查看统计门槛 →</RouterLink>
      </div>
      <div class="insight-grid">
        <article v-if="publishedUserTaskCells.length" class="insight-card panel">
          <div>
            <p class="eyebrow">User × Job To Be Done</p>
            <h3>首批用户任务聚集已经可解释</h3>
            <p>
              仅展示达到 n≥{{ analytics?.guardrails.minimum_projects_per_cell }}
              的组合；其他低样本单元格继续抑制。
            </p>
          </div>
          <ul>
            <li v-for="cell in publishedUserTaskCells" :key="`${cell.x_value}-${cell.y_value}`">
              <RouterLink
                :to="{
                  path: '/projects',
                  query: {
                    user: cell.x_value,
                    jtbd: cell.y_value,
                    analysis: 'approved',
                  },
                }"
              >
                <span>
                  {{ labelDimensionValue('target_user', cell.x_value) }} ×
                  {{ labelDimensionValue('primary_jtbd', cell.y_value) }}
                </span>
                <strong>{{ cell.count }} 个项目</strong>
              </RouterLink>
            </li>
          </ul>
          <RouterLink class="text-link" to="/insights/landscape">查看完整图谱 →</RouterLink>
        </article>
        <article v-if="latestReport" class="insight-card insight-card--report panel">
          <div>
            <p class="eyebrow">Verified project observation</p>
            <h3>{{ latestReport.title }}</h3>
            <p>{{ latestReport.summary }}</p>
          </div>
          <dl>
            <div>
              <dt>审核项目</dt>
              <dd>{{ latestReport.project_count }}</dd>
            </div>
            <div>
              <dt>证据声明</dt>
              <dd>{{ latestReport.supported_claim_count }}</dd>
            </div>
            <div>
              <dt>证据覆盖</dt>
              <dd>
                {{
                  new Intl.NumberFormat('zh-CN', {
                    style: 'percent',
                    maximumFractionDigits: 0,
                  }).format(latestReport.evidence_coverage)
                }}
              </dd>
            </div>
          </dl>
          <RouterLink class="text-link" to="/insights/reports">阅读研究报告 →</RouterLink>
        </article>
      </div>
    </section>

    <section v-else>
      <div class="section-heading">
        <div>
          <p class="eyebrow">Insights & reports</p>
          <h2>聚合洞察尚未达到发布门槛</h2>
          <p>扩大已审核项目样本后，系统会自动生成用户任务图谱与项目观察。</p>
        </div>
        <RouterLink class="text-link" to="/data">查看发布门槛 →</RouterLink>
      </div>
    </section>
  </div>
</template>

<style scoped>
.overview {
  padding-top: 18px;
}

.hero {
  display: grid;
  min-height: 480px;
  grid-template-columns: minmax(0, 1.15fr) minmax(360px, 0.85fr);
  gap: clamp(28px, 6vw, 90px);
  align-items: center;
  padding: clamp(42px, 7vw, 92px) clamp(0px, 3vw, 42px);
}

.hero__copy h1 {
  max-width: 800px;
  margin-bottom: 22px;
  font-size: clamp(44px, 6vw, 82px);
  font-weight: 570;
  letter-spacing: -0.065em;
  line-height: 1.04;
}

.hero__continuation {
  display: block;
}

.hero__nowrap {
  white-space: nowrap;
}

.hero__copy > p:not(.eyebrow) {
  max-width: 620px;
  color: var(--ink-soft);
  font-size: 19px;
}

.hero__actions {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin-top: 30px;
}

.signal {
  padding: 28px;
  border-top: 3px solid var(--blue);
  border-bottom: 1px solid var(--line-strong);
  background: var(--surface);
  box-shadow: var(--shadow-float);
}

.signal__index {
  display: block;
  margin-bottom: 54px;
  color: var(--blue);
  font-family: var(--font-mono);
  font-size: 11px;
  font-weight: 700;
}

.signal__label {
  margin-bottom: 10px;
  color: var(--ink-faint);
  font-size: 12px;
}

.signal h2 {
  margin-bottom: 22px;
  font-size: clamp(25px, 3vw, 38px);
  font-weight: 600;
  line-height: 1.25;
}

.signal__evidence {
  color: var(--ink-soft);
}

.signal__evidence strong {
  color: var(--ink);
  font-family: var(--font-mono);
}

.signal__footer {
  display: flex;
  gap: 16px;
  justify-content: space-between;
  margin-top: 30px;
  padding-top: 14px;
  border-top: 1px solid var(--line);
  color: var(--ink-faint);
  font-size: 11px;
}

.signal__footer a {
  color: var(--blue);
  font-weight: 700;
}

.metrics-strip {
  display: grid;
  grid-template-columns: repeat(6, minmax(0, 1fr));
  border-top: 1px solid var(--line);
  border-bottom: 1px solid var(--line);
}

.overview-map { display: grid; gap: 16px; }

.metrics-strip > * + * {
  border-left: 1px solid var(--line);
}

.project-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 18px;
}

.empty-panel {
  padding: 28px;
  color: var(--ink-soft);
}

.insight-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 18px;
}

.insight-card {
  display: grid;
  min-height: 360px;
  gap: 28px;
  align-content: space-between;
  padding: clamp(24px, 4vw, 42px);
  border-top: 3px solid var(--blue);
}

.insight-card--report {
  border-top-color: var(--gold);
}

.insight-card h3 {
  max-width: 620px;
  margin-bottom: 12px;
  font-size: clamp(28px, 3vw, 42px);
  line-height: 1.12;
}

.insight-card p:not(.eyebrow) {
  color: var(--ink-soft);
}

.insight-card ul,
.insight-card dl {
  margin: 0;
}

.insight-card ul {
  display: grid;
  gap: 8px;
  padding: 0;
  list-style: none;
}

.insight-card li a {
  display: flex;
  gap: 18px;
  align-items: center;
  justify-content: space-between;
  padding: 12px 0;
  border-bottom: 1px solid var(--line);
}

.insight-card li strong {
  flex: 0 0 auto;
  color: var(--blue);
  font-family: var(--font-mono);
  font-size: 12px;
}

.insight-card dl {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  border-block: 1px solid var(--line);
}

.insight-card dl > div {
  padding: 18px 0;
}

.insight-card dl > div + div {
  padding-left: 18px;
  border-left: 1px solid var(--line);
}

.insight-card dt {
  color: var(--ink-faint);
  font-size: 11px;
}

.insight-card dd {
  margin: 5px 0 0;
  font-family: var(--font-mono);
  font-size: 28px;
}

@media (max-width: 1080px) {
  .hero {
    grid-template-columns: 1fr;
  }

  .metrics-strip {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }

  .project-grid {
    grid-template-columns: 1fr;
  }

  .insight-grid {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 680px) {
  .hero {
    min-height: 0;
    padding-block: 34px;
  }

  .hero__copy h1 {
    font-size: 40px;
  }

  .signal__index {
    margin-bottom: 32px;
  }

  .metrics-strip {
    grid-template-columns: 1fr 1fr;
  }

  .metrics-strip > * + * {
    border-left: 0;
  }

  .insight-card {
    min-height: 0;
  }
}
</style>
