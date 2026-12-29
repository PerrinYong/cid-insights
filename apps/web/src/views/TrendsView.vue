<script setup lang="ts">
import PeriodPanel from '@/components/projects/PeriodPanel.vue'
import { chartTheme } from '@/theme'
import { comparisonQuestion, metricName, topicName } from '@/content/metric-labels'
import type { EChartsCoreOption } from 'echarts/core'
import { computed, onMounted, ref, shallowRef } from 'vue'

import ChartPanel from '@/components/charts/ChartPanel.vue'
import DeferredAnalyticsChart from '@/components/charts/DeferredAnalyticsChart.vue'
import DataLoadErrorNotice from '@/components/data/DataLoadErrorNotice.vue'
import DataLoadingNotice from '@/components/data/DataLoadingNotice.vue'
import DataScopeNotice from '@/components/data/DataScopeNotice.vue'
import MeaningBoundary from '@/components/data/MeaningBoundary.vue'
import TimeScope from '@/components/data/TimeScope.vue'
import InsightCandidateGroups from '@/components/trends/InsightCandidateGroups.vue'
import EvidenceGrade from '@/components/data/EvidenceGrade.vue'
import Breadcrumbs from '@/components/layout/Breadcrumbs.vue'
import SectionNav from '@/components/layout/SectionNav.vue'
import {
  loadTrendProjects,
  loadOverview,
  loadSignalIndex,
  loadTrendsAnalytics,
  type AnalyticsPayload,
  type OverviewPayload,
  type ProjectReferencePayload,
  type SignalIndexPayload,
} from '@/data/serving'
import { labelDimensionValue } from '@/taxonomy/labels'

const overview = shallowRef<OverviewPayload>()
const analytics = shallowRef<AnalyticsPayload>()
const projectIndex = shallowRef<ProjectReferencePayload>()
const signalIndex = shallowRef<SignalIndexPayload>()
const loadError = ref('')
const projectIndexError = ref('')
const selectedMonths = ref<12 | 24 | 0>(12)
const signalDimension = ref('all')
const signalGrade = ref('all')
const signalPage = ref(1)
const dataReady = computed(() => Boolean(overview.value && analytics.value && signalIndex.value))

async function loadPageData(): Promise<void> {
  loadError.value = ''
  projectIndexError.value = ''
  overview.value = undefined
  analytics.value = undefined
  projectIndex.value = undefined
  signalIndex.value = undefined
  void loadOverview()
    .then((payload) => { overview.value = payload })
    .catch((error: unknown) => {
      loadError.value = error instanceof Error ? error.message : '无法读取趋势摘要。'
    })
  void loadTrendsAnalytics()
    .then((payload) => { analytics.value = payload })
    .catch((error: unknown) => {
      loadError.value = error instanceof Error ? error.message : '无法读取趋势数据。'
    })
  void loadTrendProjects()
    .then((payload) => { projectIndex.value = payload })
    .catch((error: unknown) => {
      projectIndexError.value =
        error instanceof Error ? error.message : '代表项目索引暂时不可用。'
    })
  void loadSignalIndex()
    .then((payload) => { signalIndex.value = payload })
    .catch((error: unknown) => {
      loadError.value = error instanceof Error ? error.message : '无法读取完整趋势信号。'
    })
}

onMounted(loadPageData)

const visiblePoints = computed(() => {
  const points = overview.value?.monthly_collection ?? []
  return selectedMonths.value ? points.slice(-selectedMonths.value) : points
})
const collectionRows = computed(() =>
  visiblePoints.value.map((point) => ({
    month: point.month,
    count: point.count,
  })),
)
const statusRows = computed(() => {
  const distribution = overview.value?.distributions.find(
    (item) => item.dimension === 'status',
  )
  return (distribution?.items ?? []).map((item) => ({
    status: labelDimensionValue('status', item.value),
    count: item.count,
  }))
})
const trendWindows = computed(() => analytics.value?.trend_windows ?? [])
const trendPeriodStart = computed(() => trendWindows.value.find((item) => item.window === 'comparison')?.start)
const trendPeriodEnd = computed(() => trendWindows.value.find((item) => item.window === 'recent')?.end)
const researchChartIds = [
  'chart-validated-signals',
  'chart-calendar_month-primary_domain',
  'chart-calendar_month-technical_domain',
  'chart-calendar_month-human_need',
]
const leadingSignals = computed(() => signalIndex.value?.signals.slice(0, 6) ?? [])
const signalDimensions = computed(() => Object.keys(signalIndex.value?.dimension_counts ?? {}))
const filteredSignals = computed(() =>
  (signalIndex.value?.signals ?? []).filter(
    (signal) =>
      (signalDimension.value === 'all' || signal.dimension === signalDimension.value) &&
      (signalGrade.value === 'all' || signal.evidence_grade === signalGrade.value),
  ),
)
const visibleSignals = computed(() =>
  filteredSignals.value.slice((signalPage.value - 1) * 20, signalPage.value * 20),
)
const signalPageCount = computed(() => Math.max(1, Math.ceil(filteredSignals.value.length / 20)))

function resetSignalPage(): void {
  signalPage.value = 1
}
const percentage = new Intl.NumberFormat('zh-CN', {
  style: 'percent',
  maximumFractionDigits: 1,
})

function trendWindowStatus(window: AnalyticsPayload['trend_windows'][number]): string {
  if (window.eligible_for_comparison) return '可比较'
  if (
    !window.minimum_project_count_met ||
    !window.minimum_analysis_coverage_met
  ) {
    return '样本不足'
  }
  return '时间不均衡'
}

const collectionColumns = [
  { key: 'month', label: '收录月份' },
  { key: 'count', label: '项目数' },
]
const statusColumns = [
  { key: 'status', label: '项目状态' },
  { key: 'count', label: '项目数' },
]

const trendOption = computed<EChartsCoreOption>(() => ({
  aria: {
    show: true,
    description: '按上游收录月份展示项目数量；收录日期不等同于项目发布日期。',
  },
  animation: false,
  tooltip: { ...chartTheme.value.tooltip, trigger: 'axis', valueFormatter: (value: unknown) => `${value} 个项目` },
  grid: { top: 34, right: 34, bottom: 44, left: 50 },
  xAxis: {
    type: 'category',
    boundaryGap: false,
    data: visiblePoints.value.map((point) => point.month),
    axisLine: { lineStyle: { color: chartTheme.value.grid } },
    axisTick: { show: false },
    axisLabel: { color: chartTheme.value.text, fontSize: 11 },
  },
  yAxis: {
    type: 'value',
    min: 0,
    axisLine: { show: false },
    axisTick: { show: false },
    axisLabel: { color: chartTheme.value.text, fontSize: 11 },
    splitLine: { lineStyle: { color: chartTheme.value.grid } },
  },
  series: [
    {
      type: 'line',
      data: visiblePoints.value.map((point) => point.count),
      showSymbol: false,
      lineStyle: { color: chartTheme.value.palette[0], width: 3 },
      areaStyle: { color: chartTheme.value.palette[0], opacity: .08 },
    },
  ],
}))

const statusOption = computed<EChartsCoreOption>(() => {
  const distribution = overview.value?.distributions.find(
    (item) => item.dimension === 'status',
  )
  const items = distribution?.items ?? []
  return {
    aria: { show: true, description: '按上游状态符号展示项目构成。' },
    animation: false,
    tooltip: { ...chartTheme.value.tooltip, trigger: 'axis' },
    grid: { top: 20, right: 50, bottom: 35, left: 90 },
    xAxis: {
      type: 'value',
      splitLine: { lineStyle: { color: chartTheme.value.grid } },
      axisLabel: { color: chartTheme.value.text },
    },
    yAxis: {
      type: 'category',
      inverse: true,
      data: items.map((item) => labelDimensionValue('status', item.value)),
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: { color: chartTheme.value.text },
    },
    series: [
      {
        type: 'bar',
        data: items.map((item) => item.count),
        barWidth: 14,
        itemStyle: { color: chartTheme.value.palette[0], borderRadius: 3 },
        label: { show: true, position: 'right', color: chartTheme.value.text },
      },
    ],
  }
})
</script>

<template>
  <div class="page">
    <SectionNav section="analytics" />
    <Breadcrumbs current="趋势分析" />
    <header class="page-header">
      <div>
        <p class="eyebrow">Trends</p>
        <h1 class="page-title">趋势分析</h1>
        <p class="page-lede">
          哪些需求、产品、商业和技术方向持续增长、减弱或发生结构变化？每条信号都保留两期样本、代表项目与解释边界。
        </p>
      </div>
    </header>
    <PeriodPanel />

    <DataLoadErrorNotice
      v-if="loadError"
      :message="loadError"
      @retry="loadPageData"
    />
    <DataLoadingNotice v-else-if="!dataReady" message="正在读取趋势与比较窗口…" />
    <DataScopeNotice v-else-if="overview" :meta="overview.meta" />
    <TimeScope
      v-if="overview && trendPeriodStart && trendPeriodEnd"
      scope="trend"
      :period-start="trendPeriodStart"
      :period-end="trendPeriodEnd"
      :data-updated-at="overview.meta.generated_at"
    />
    <MeaningBoundary v-if="overview" />

    <section
      v-if="dataReady && !analytics?.insight_candidates.length"
      class="trend-callout"
    >
      <span class="trend-callout__number">{{ overview?.meta.analyzed_sample_size ?? '—' }}</span>
      <div>
        <p class="eyebrow">Interpretation threshold</p>
        <h2>已分析的项目还不够，暂时无法比较变化。</h2>
        <p>
          每个对比窗口至少需要
          {{ analytics?.guardrails.minimum_projects_per_period ?? 10 }}
          个已审核项目、达到
          {{
            percentage.format(
              analytics?.guardrails.minimum_analysis_coverage_per_period ?? 0.1,
            )
          }}
          的分析覆盖率；单一分类至少需要
          {{ analytics?.guardrails.minimum_projects_per_cell ?? 5 }} 个项目。当前不会用偏向近期的
          研究样本生成趋势结论。
        </p>
      </div>
    </section>

    <InsightCandidateGroups
      v-else-if="dataReady"
      :candidates="analytics?.insight_candidates ?? []"
      :projects="projectIndex?.projects ?? []"
      :project-index-error="projectIndexError"
    />

    <section v-if="dataReady && analytics?.research" class="research-summary">
      <header class="section-heading">
        <div>
          <p class="eyebrow">Validated research signals</p>
          <h2>哪些变化有较充分的证据？</h2>
        </div>
        <p>{{ analytics.research.temporal_semantics.public_interpretation }}</p>
      </header>
      <div v-if="leadingSignals.length" class="research-signals">
        <RouterLink
          v-for="signal in leadingSignals"
          :key="signal.insight_id"
          class="panel"
          :to="`/analytics/trends/${signal.insight_id}`"
        >
          <EvidenceGrade :grade="signal.evidence_grade" />
          <h3>{{ metricName(signal) }}</h3>
          <p>{{ comparisonQuestion(signal.metric_id) }}</p>
          <p>
            近期 {{ percentage.format(signal.recent_share) }}；对照期
            {{ percentage.format(signal.baseline_share) }}；变化
            {{ signal.share_change_pp.toFixed(1) }} 个百分点。
          </p>
          <small>查看指标口径、代表项目与解释边界 →</small>
        </RouterLink>
      </div>
      <div v-else class="research-empty panel">
        当前没有达到实际幅度门槛的变化；“无结论”是正式研究结果。
      </div>
    </section>

    <section v-if="dataReady" class="signal-catalog" aria-labelledby="signal-catalog-title">
      <header class="section-heading">
        <div>
          <p class="eyebrow">Complete signal catalog</p>
          <h2 id="signal-catalog-title">完整趋势信号</h2>
          <p>共 {{ signalIndex?.total }} 条。按类别或证据强弱筛选，点开名称查看具体时段和项目。</p>
        </div>
      </header>
      <div class="signal-filters panel">
        <label>
          分析维度
          <select v-model="signalDimension" @change="resetSignalPage">
            <option value="all">全部维度</option>
            <option v-for="dimension in signalDimensions" :key="dimension" :value="dimension">
              {{ topicName(dimension) }}（{{ signalIndex?.dimension_counts[dimension] }}）
            </option>
          </select>
        </label>
        <label>
          证据等级
          <select v-model="signalGrade" @change="resetSignalPage">
            <option value="all">全部等级</option>
            <option value="strong">强证据</option>
            <option value="moderate">中等证据</option>
            <option value="watch">观察信号</option>
          </select>
        </label>
        <span>{{ filteredSignals.length }} 条结果</span>
      </div>
      <div class="signal-table-wrap panel">
        <table class="signal-table">
          <thead><tr><th>信号</th><th>维度</th><th>近期 / 对照期</th><th>变化</th><th>证据</th></tr></thead>
          <tbody>
            <tr v-for="signal in visibleSignals" :key="signal.insight_id">
              <th scope="row"><RouterLink :to="`/analytics/trends/${signal.insight_id}`">{{ metricName(signal) }}</RouterLink></th>
              <td>{{ topicName(signal.dimension ?? 'not_applicable') }}<small v-if="signal.dimension_value">{{ labelDimensionValue(signal.dimension ?? '', signal.dimension_value) }}</small></td>
              <td>{{ percentage.format(signal.recent_share) }} / {{ percentage.format(signal.baseline_share) }}</td>
              <td :class="signal.share_change_pp >= 0 ? 'positive' : 'negative'">{{ signal.share_change_pp >= 0 ? '+' : '' }}{{ signal.share_change_pp.toFixed(1) }} 个百分点</td>
              <td><EvidenceGrade :grade="signal.evidence_grade" /></td>
            </tr>
          </tbody>
        </table>
      </div>
      <nav class="pagination" aria-label="趋势信号分页">
        <button :disabled="signalPage === 1" @click="signalPage -= 1">上一页</button>
        <span>第 {{ signalPage }} / {{ signalPageCount }} 页</span>
        <button :disabled="signalPage === signalPageCount" @click="signalPage += 1">下一页</button>
      </nav>
    </section>

    <section v-if="dataReady" class="research-charts">
      <DeferredAnalyticsChart
        v-for="chartId in researchChartIds"
        :key="chartId"
        :chart-id="chartId"
      />
    </section>

    <section
      v-if="dataReady && trendWindows.length"
      class="trend-coverage"
      aria-labelledby="trend-coverage-title"
    >
      <header>
        <p class="eyebrow">Comparison readiness</p>
        <h2 id="trend-coverage-title">两个时段的样本是否足够？</h2>
        <p>
          覆盖率分母是该收录窗口内的全部项目，分子是已通过审核的项目分析。两个窗口都达到门槛后，
          且各 30 天分段不存在时间偏置时，程序才会生成占比变化候选。
        </p>
      </header>
      <div class="trend-coverage__grid">
        <article
          v-for="window in trendWindows"
          :key="window.window"
          class="panel trend-window"
        >
          <div class="trend-window__heading">
            <div>
              <p class="eyebrow">
                {{ window.window === 'recent' ? 'Recent window' : 'Comparison window' }}
              </p>
              <h3>{{ window.window === 'recent' ? '近期窗口' : '对照窗口' }}</h3>
            </div>
            <span
              class="trend-window__status"
              :class="{ 'trend-window__status--ready': window.eligible_for_comparison }"
            >
              {{ trendWindowStatus(window) }}
            </span>
          </div>
          <p class="trend-window__period">{{ window.start }}—{{ window.end }}</p>
          <strong>{{ percentage.format(window.analysis_coverage) }}</strong>
          <p>
            已审核 {{ window.analyzed_project_count }} /
            {{ window.total_project_count }} 个收录项目
          </p>
          <ul>
            <li>
              数量门槛：
              {{ window.minimum_project_count_met ? '已达到' : '未达到' }}
            </li>
            <li>
              覆盖率门槛：
              {{ window.minimum_analysis_coverage_met ? '已达到' : '未达到' }}
            </li>
            <li>
              时间分布门槛：
              {{ window.temporal_balance_met ? '已达到' : '未达到' }}
            </li>
          </ul>
        </article>
      </div>
    </section>

    <header v-if="dataReady" class="section-heading">
      <h2>每月收录了多少项目？</h2>
      <div class="period-switch">
        <button
          :class="{ 'period-switch__active': selectedMonths === 12 }"
          type="button"
          @click="selectedMonths = 12"
        >
          近 12 个月
        </button>
        <button
          :class="{ 'period-switch__active': selectedMonths === 24 }"
          type="button"
          @click="selectedMonths = 24"
        >
          近 24 个月
        </button>
        <button
          :class="{ 'period-switch__active': selectedMonths === 0 }"
          type="button"
          @click="selectedMonths = 0"
        >
          全部
        </button>
      </div>
    </header>
    <div v-if="dataReady" class="chart-grid">
      <ChartPanel
        class="span-7"
        title="每月项目收录量"
        :subtitle="`${visiblePoints[0]?.month ?? '—'} 至 ${visiblePoints.at(-1)?.month ?? '—'} · 按收录日期去重统计`"
        :option="trendOption"
        :data-columns="collectionColumns"
        :data-rows="collectionRows"
        :download-name="`cid-insights-collection-trend-${overview?.meta.data_version ?? 'current'}.csv`"
      />
      <ChartPanel
        class="span-5"
        title="当前项目状态构成"
        :subtitle="`按名录记录的状态统计 · 全部项目 ${overview?.meta.sample_size ?? 0}`"
        :option="statusOption"
        :data-columns="statusColumns"
        :data-rows="statusRows"
        :download-name="`cid-insights-project-status-${overview?.meta.data_version ?? 'current'}.csv`"
      />
    </div>
  </div>
</template>

<style scoped>
.period-switch {
  display: flex;
  padding: 3px;
  border: 1px solid var(--line);
  border-radius: 999px;
  background: var(--surface);
}

.period-switch button {
  padding: 7px 12px;
  border-radius: 999px;
  color: var(--ink-faint);
  background: transparent;
  cursor: pointer;
  font-size: 12px;
}

.period-switch__active {
  color: var(--canvas) !important;
  background: var(--ink) !important;
}

.trend-callout {
  display: grid;
  grid-template-columns: 180px minmax(0, 760px);
  gap: 32px;
  align-items: center;
  padding: 34px;
  border-top: 3px solid var(--gold);
  background: var(--surface);
}

.trend-callout__number {
  font-family: var(--font-mono);
  font-size: 64px;
  letter-spacing: -0.08em;
}

.trend-callout h2 {
  margin-bottom: 10px;
  font-size: 25px;
}

.trend-callout p:last-child {
  margin-bottom: 0;
  color: var(--ink-soft);
}

.trend-coverage {
  display: grid;
  gap: 18px;
}

.trend-coverage > header {
  max-width: 760px;
}

.trend-coverage > header p:last-child {
  margin-bottom: 0;
  color: var(--ink-soft);
}

.trend-coverage__grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
}

.trend-window {
  padding: 24px;
}

.trend-window__heading {
  display: flex;
  justify-content: space-between;
  gap: 20px;
  align-items: flex-start;
}

.trend-window h3 {
  margin-top: 4px;
  font-size: 21px;
}

.trend-window__status {
  padding: 5px 9px;
  border: 1px solid var(--gold);
  border-radius: 999px;
  color: var(--gold-strong);
  font-size: 12px;
}

.trend-window__status--ready {
  border-color: var(--olive);
  color: var(--olive);
}

.trend-window__period,
.trend-window > p,
.trend-window li {
  color: var(--ink-faint);
  font-size: 12px;
}

.trend-window > strong {
  display: block;
  margin: 16px 0 2px;
  font-family: var(--font-mono);
  font-size: 42px;
  font-variant-numeric: tabular-nums;
  letter-spacing: 0;
}

.trend-window ul {
  display: flex;
  gap: 16px;
  margin: 18px 0 0;
  padding: 14px 0 0;
  border-top: 1px solid var(--line);
  list-style: none;
}

.research-summary,
.research-charts {
  display: grid;
  gap: 18px;
}

.research-signals {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
}

.research-signals article,
.research-empty {
  padding: 22px;
}

.research-signals h3 {
  margin: 12px 0 9px;
  font-size: 18px;
}

.research-signals p {
  color: var(--ink-soft);
  font-variant-numeric: tabular-nums;
}

.research-signals small {
  color: var(--ink-faint);
}

.research-signals a { display: block; color: inherit; text-decoration: none; }
.signal-catalog { display: grid; gap: 14px; }
.signal-filters { display: flex; gap: 18px; align-items: end; padding: 16px; }
.signal-filters label { display: grid; gap: 5px; color: var(--ink-faint); font-size: 12px; }
.signal-filters select { min-width: 180px; padding: 8px 10px; border: 1px solid var(--line); border-radius: 6px; background: var(--surface); }
.signal-filters > span { margin-left: auto; color: var(--ink-faint); font-size: 12px; }
.signal-table-wrap { overflow-x: auto; }
.signal-table { width: 100%; min-width: 820px; border-collapse: collapse; }
.signal-table th, .signal-table td { padding: 13px 15px; border-bottom: 1px solid var(--line); text-align: left; vertical-align: middle; }
.signal-table thead th { color: var(--ink-faint); font-size: 11px; font-weight: 650; }
.signal-table tbody th { max-width: 320px; }
.signal-table tbody th a { color: var(--blue); }
.signal-table td { font-family: var(--font-mono); font-size: 12px; }
.signal-table td small { display: block; color: var(--ink-faint); font-family: var(--font-sans); }
.positive { color: var(--olive); }
.negative { color: var(--orange); }
.pagination { display: flex; gap: 14px; align-items: center; justify-content: center; }
.pagination button { min-height: 36px; padding: 6px 12px; border: 1px solid var(--line); border-radius: 999px; background: var(--surface); cursor: pointer; }
.pagination button:disabled { opacity: 0.45; cursor: not-allowed; }
.pagination span { color: var(--ink-faint); font-size: 12px; }

@media (max-width: 720px) {
  .trend-callout {
    grid-template-columns: 1fr;
  }

  .trend-coverage__grid {
    grid-template-columns: 1fr;
  }

  .research-signals {
    grid-template-columns: 1fr;
  }

  .signal-filters { align-items: stretch; flex-direction: column; }

  .signal-filters > span { margin-left: 0; }
}
</style>
