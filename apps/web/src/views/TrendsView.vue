<script setup lang="ts">
import type { EChartsCoreOption } from 'echarts/core'
import { computed, onMounted, ref } from 'vue'

import ChartPanel from '@/components/charts/ChartPanel.vue'
import {
  labelDimensionValue,
  loadAnalytics,
  loadOverview,
  type AnalyticsPayload,
  type OverviewPayload,
} from '@/data/serving'

const overview = ref<OverviewPayload>()
const analytics = ref<AnalyticsPayload>()
const loadError = ref('')
const selectedMonths = ref<12 | 24 | 0>(12)

onMounted(async () => {
  try {
    ;[overview.value, analytics.value] = await Promise.all([
      loadOverview(),
      loadAnalytics(),
    ])
  } catch (error) {
    loadError.value = error instanceof Error ? error.message : '无法读取趋势数据。'
  }
})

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
const percentage = new Intl.NumberFormat('zh-CN', {
  style: 'percent',
  maximumFractionDigits: 1,
})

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
      当前提供全量收录时间序列与状态构成；语义趋势将在已审核分析样本达到门槛后发布。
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

    <div v-if="loadError" class="data-notice" role="alert">{{ loadError }}</div>
    <div v-else-if="overview" class="data-notice">
      样本 n={{ overview.meta.sample_size.toLocaleString('zh-CN') }} ·
      已审核分析 n={{ overview.meta.analyzed_sample_size }} ·
      收录日期不是发布日期
    </div>

    <section v-if="!analytics?.insight_candidates.length" class="trend-callout">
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

    <section v-else class="insight-candidates">
      <header>
        <p class="eyebrow">Evidence-qualified changes</p>
        <h2>达到样本门槛的语义变化</h2>
      </header>
      <article
        v-for="candidate in analytics.insight_candidates"
        :key="candidate.insight_id"
        class="panel insight-candidate"
      >
        <div>
          <span>{{ candidate.strength === 'moderate' ? '中等信号' : '弱信号' }}</span>
          <h3>
            {{ labelDimensionValue(candidate.dimension, candidate.value) }}
            {{ candidate.direction === 'increasing' ? '占比上升' : '占比下降' }}
          </h3>
        </div>
        <dl>
          <div>
            <dt>近期</dt>
            <dd>
              {{ candidate.metrics.recent_count }} /
              {{ candidate.metrics.recent_sample_size }}
            </dd>
          </div>
          <div>
            <dt>对照期</dt>
            <dd>
              {{ candidate.metrics.previous_count }} /
              {{ candidate.metrics.previous_sample_size }}
            </dd>
          </div>
          <div>
            <dt>占比变化</dt>
            <dd>
              {{
                new Intl.NumberFormat('zh-CN', {
                  style: 'percent',
                  maximumFractionDigits: 1,
                  signDisplay: 'always',
                }).format(candidate.metrics.share_change)
              }}
            </dd>
          </div>
        </dl>
        <p>{{ candidate.limitations.join(' ') }}</p>
      </article>
    </section>

    <section v-if="trendWindows.length" class="trend-coverage" aria-labelledby="trend-coverage-title">
      <header>
        <p class="eyebrow">Comparison readiness</p>
        <h2 id="trend-coverage-title">语义趋势的时间窗口覆盖</h2>
        <p>
          覆盖率分母是该收录窗口内的全部项目，分子是已通过审核的项目分析。两个窗口都达到门槛后，
          程序才会生成占比变化候选。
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
              {{ window.eligible_for_comparison ? '可比较' : '样本不足' }}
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
          </ul>
        </article>
      </div>
    </section>

    <div class="chart-grid">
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

.insight-candidates {
  display: grid;
  gap: 16px;
}

.insight-candidate {
  display: grid;
  grid-template-columns: minmax(220px, 1fr) minmax(320px, 1fr);
  gap: 24px;
  padding: 24px;
}

.insight-candidate h3 {
  margin-top: 6px;
  font-size: 24px;
}

.insight-candidate span,
.insight-candidate p,
.insight-candidate dt {
  color: var(--ink-faint);
  font-size: 12px;
}

.insight-candidate dl {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  margin: 0;
}

.insight-candidate dd {
  margin: 4px 0 0;
  font-family: var(--font-mono);
  font-size: 18px;
}

.insight-candidate p {
  grid-column: 1 / -1;
  margin: 0;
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
  letter-spacing: -0.06em;
}

.trend-window ul {
  display: flex;
  gap: 16px;
  margin: 18px 0 0;
  padding: 14px 0 0;
  border-top: 1px solid var(--line);
  list-style: none;
}

@media (max-width: 720px) {
  .trend-callout {
    grid-template-columns: 1fr;
  }

  .insight-candidate {
    grid-template-columns: 1fr;
  }

  .trend-coverage__grid {
    grid-template-columns: 1fr;
  }
}
</style>
