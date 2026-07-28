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
          个已审核项目，单一分类至少需要
          {{ analytics?.guardrails.minimum_projects_per_cell ?? 5 }} 个项目。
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

@media (max-width: 720px) {
  .trend-callout {
    grid-template-columns: 1fr;
  }

  .insight-candidate {
    grid-template-columns: 1fr;
  }
}
</style>
