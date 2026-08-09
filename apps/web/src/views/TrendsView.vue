<script setup lang="ts">
import type { EChartsCoreOption } from 'echarts/core'
import { computed, onMounted, ref } from 'vue'

import ChartPanel from '@/components/charts/ChartPanel.vue'
import AnalyticsChart from '@/components/charts/AnalyticsChart.vue'
import DataLoadErrorNotice from '@/components/data/DataLoadErrorNotice.vue'
import DataLoadingNotice from '@/components/data/DataLoadingNotice.vue'
import DataScopeNotice from '@/components/data/DataScopeNotice.vue'
import InsightCandidateGroups from '@/components/trends/InsightCandidateGroups.vue'
import EvidenceGrade from '@/components/data/EvidenceGrade.vue'
import {
  loadAnalytics,
  loadOverview,
  loadProjects,
  type AnalyticsPayload,
  type OverviewPayload,
  type ProjectIndexPayload,
} from '@/data/serving'

const overview = ref<OverviewPayload>()
const analytics = ref<AnalyticsPayload>()
const projectIndex = ref<ProjectIndexPayload>()
const loadError = ref('')
const projectIndexError = ref('')
const selectedMonths = ref<12 | 24 | 0>(12)
const dataReady = computed(() => Boolean(overview.value && analytics.value))

async function loadPageData(): Promise<void> {
  loadError.value = ''
  projectIndexError.value = ''
  overview.value = undefined
  analytics.value = undefined
  projectIndex.value = undefined
  try {
    const projectIndexPromise = loadProjects().catch((error: unknown) => {
      projectIndexError.value =
        error instanceof Error ? error.message : '代表项目索引暂时不可用。'
      return undefined
    })
    ;[overview.value, analytics.value, projectIndex.value] = await Promise.all([
      loadOverview(),
      loadAnalytics(),
      projectIndexPromise,
    ])
  } catch (error) {
    loadError.value = error instanceof Error ? error.message : '无法读取趋势数据。'
  }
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
    status: item.label,
    count: item.count,
  }))
})
const trendWindows = computed(() => analytics.value?.trend_windows ?? [])
const researchChartPairs = computed(() => {
  const research = analytics.value?.research
  if (!research) return []
  const preferred = [
    'chart-validated-signals',
    'chart-calendar_month-primary_domain',
    'chart-calendar_month-technical_domain',
    'chart-calendar_month-human_need',
  ]
  return preferred.flatMap((chartId) => {
    const spec = research.chart_specs.find((item) => item.chart_id === chartId)
    if (!spec) return []
    const dataset = research.chart_datasets.find(
      (item) => item.dataset_id === spec.dataset_id,
    )
    return dataset ? [{ spec, dataset }] : []
  })
})
const researchCandidates = computed(
  () => analytics.value?.research.insight_candidates.slice(0, 8) ?? [],
)
const researchComparisons = computed(
  () => new Map(analytics.value?.research.comparisons.map((item) => [item.comparison_id, item])),
)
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
  tooltip: { trigger: 'axis', valueFormatter: (value: unknown) => `${value} 个项目` },
  grid: { top: 34, right: 34, bottom: 44, left: 50 },
  xAxis: {
    type: 'category',
    boundaryGap: false,
    data: visiblePoints.value.map((point) => point.month),
    axisLine: { lineStyle: { color: '#bbb9b0' } },
    axisTick: { show: false },
    axisLabel: { color: '#59635f', fontSize: 11 },
  },
  yAxis: {
    type: 'value',
    min: 0,
    axisLine: { show: false },
    axisTick: { show: false },
    axisLabel: { color: '#59635f', fontSize: 11 },
    splitLine: { lineStyle: { color: '#e7e4dc' } },
  },
  series: [
    {
      type: 'line',
      data: visiblePoints.value.map((point) => point.count),
      showSymbol: false,
      lineStyle: { color: '#2359c4', width: 3 },
      areaStyle: { color: 'rgba(35,89,196,.08)' },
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
    tooltip: { trigger: 'axis' },
    grid: { top: 20, right: 50, bottom: 35, left: 90 },
    xAxis: {
      type: 'value',
      splitLine: { lineStyle: { color: '#e7e4dc' } },
      axisLabel: { color: '#59635f' },
    },
    yAxis: {
      type: 'category',
      inverse: true,
      data: items.map((item) => item.label),
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: { color: '#4d5a57' },
    },
    series: [
      {
        type: 'bar',
        data: items.map((item) => item.count),
        barWidth: 14,
        itemStyle: { color: '#2359c4', borderRadius: 3 },
        label: { show: true, position: 'right', color: '#17201f' },
      },
    ],
  }
})
</script>

<template>
  <div class="page">
    <header class="page-header">
      <div>
        <p class="eyebrow">Trends</p>
        <h1 class="page-title">先准确描述收录变化，再解释产品趋势。</h1>
        <p class="page-lede">
          当前展示全量收录时间序列，并把达到门槛的语义变化作为待验证信号；
          每条信号同时保留两期样本、代表项目与解释边界。
        </p>
      </div>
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

    <DataLoadErrorNotice
      v-if="loadError"
      :message="loadError"
      @retry="loadPageData"
    />
    <DataLoadingNotice v-else-if="!dataReady" message="正在读取趋势与比较窗口…" />
    <DataScopeNotice v-else-if="overview" :meta="overview.meta" />

    <section
      v-if="dataReady && !analytics?.insight_candidates.length"
      class="trend-callout"
    >
      <span class="trend-callout__number">{{ overview?.meta.analyzed_sample_size ?? '—' }}</span>
      <div>
        <p class="eyebrow">Interpretation threshold</p>
        <h2>语义样本不足，暂不发布“增长最快领域”或“最大占比变化”。</h2>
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
          <h2>效应、不确定性和敏感性共同决定结论强度</h2>
        </div>
        <p>{{ analytics.research.temporal_semantics.public_interpretation }}</p>
      </header>
      <div v-if="researchCandidates.length" class="research-signals">
        <article v-for="candidate in researchCandidates" :key="candidate.insight_id" class="panel">
          <EvidenceGrade :grade="candidate.evidence_grade" />
          <h3>{{ candidate.question }}</h3>
          <p v-if="researchComparisons.get(candidate.comparison_id)">
            近期 {{ percentage.format(researchComparisons.get(candidate.comparison_id)!.recent_share) }}；
            基线 {{ percentage.format(researchComparisons.get(candidate.comparison_id)!.baseline_share) }}；
            变化 {{ researchComparisons.get(candidate.comparison_id)!.share_change_pp.toFixed(1) }} 个百分点。
          </p>
          <small>{{ candidate.limitations[0] }}</small>
        </article>
      </div>
      <div v-else class="research-empty panel">
        当前没有达到实际幅度门槛的变化；“无结论”是正式研究结果。
      </div>
    </section>

    <section v-if="researchChartPairs.length" class="research-charts">
      <AnalyticsChart
        v-for="pair in researchChartPairs"
        :key="pair.spec.chart_id"
        :spec="pair.spec"
        :dataset="pair.dataset"
      />
    </section>

    <section
      v-if="dataReady && trendWindows.length"
      class="trend-coverage"
      aria-labelledby="trend-coverage-title"
    >
      <header>
        <p class="eyebrow">Comparison readiness</p>
        <h2 id="trend-coverage-title">语义趋势的时间窗口覆盖</h2>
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

    <div v-if="dataReady" class="chart-grid">
      <ChartPanel
        class="span-7"
        title="每月项目收录量"
        :subtitle="`所选时间范围 · 去重项目 n=${overview?.meta.sample_size ?? 0}`"
        :option="trendOption"
        :data-columns="collectionColumns"
        :data-rows="collectionRows"
        :download-name="`cid-insights-collection-trend-${overview?.meta.data_version ?? 'current'}.csv`"
      />
      <ChartPanel
        class="span-5"
        title="当前项目状态构成"
        :subtitle="`上游状态符号 · 去重项目 n=${overview?.meta.sample_size ?? 0}`"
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
  color: #fff !important;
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
  color: #765814;
  font-size: 12px;
}

.trend-window__status--ready {
  border-color: #80a69a;
  color: #256152;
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
}
</style>
