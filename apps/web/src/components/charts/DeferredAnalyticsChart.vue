<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, shallowRef } from 'vue'

import type AnalyticsChart from '@/components/charts/AnalyticsChart.vue'
import { english } from '@/locale'
import DataLoadErrorNotice from '@/components/data/DataLoadErrorNotice.vue'
import { loadAnalyticsChart, type AnalyticsChartModule } from '@/data/serving'

const props = defineProps<{ chartId: string }>()
const host = ref<HTMLElement>()
const module = shallowRef<AnalyticsChartModule>()
const renderer = shallowRef<typeof AnalyticsChart>()
const loadError = ref('')
let observer: IntersectionObserver | undefined

async function loadChart(): Promise<void> {
  if (module.value) return
  loadError.value = ''
  try {
    const [data, component] = await Promise.all([
      loadAnalyticsChart(props.chartId),
      import('@/components/charts/AnalyticsChart.vue'),
    ])
    renderer.value = component.default
    module.value = data
  } catch (error) {
    loadError.value = english ? 'Chart data is unavailable.' : error instanceof Error ? error.message : '图表暂时不可用。'
  }
}

onMounted(() => {
  if (!('IntersectionObserver' in window)) return void loadChart()
  observer = new IntersectionObserver(
    (entries) => {
      if (!entries.some((entry) => entry.isIntersecting)) return
      observer?.disconnect()
      void loadChart()
    },
    { rootMargin: '600px 0px' },
  )
  if (host.value) observer.observe(host.value)
})

onBeforeUnmount(() => observer?.disconnect())
</script>

<template>
  <div ref="host" class="deferred-chart">
    <component
      :is="renderer"
      v-if="module && renderer"
      :spec="module.spec"
      :dataset="module.dataset"
      :drilldown-shard-size="module.drilldown_shard_size"
      :full-row-count="module.full_row_count"
      :data-page-count="module.data_page_count"
    />
    <DataLoadErrorNotice
      v-else-if="loadError"
      :message="loadError"
      @retry="loadChart"
    />
    <div
      v-else
      class="chart-skeleton"
      role="status"
      aria-live="polite"
      aria-busy="true"
      :aria-label="english ? 'Loading chart data' : '图表内容正在准备'"
    >
      <span></span><span></span><span></span><span></span>
    </div>
  </div>
</template>

<style scoped>
.deferred-chart { min-width: 0; min-height: 440px; }
.chart-skeleton {
  display: grid;
  min-height: 440px;
  grid-template-columns: repeat(4, 1fr);
  gap: 12px;
  align-items: end;
  padding: 54px 42px 36px;
  border: 1px solid var(--line);
  background: var(--surface);
}
.chart-skeleton span {
  border-radius: 3px 3px 0 0;
  background: var(--surface-muted);
  animation: chart-pulse 1.8s ease-in-out infinite alternate;
}
.chart-skeleton span:nth-child(1) { height: 44%; }
.chart-skeleton span:nth-child(2) { height: 72%; }
.chart-skeleton span:nth-child(3) { height: 58%; }
.chart-skeleton span:nth-child(4) { height: 84%; }
@keyframes chart-pulse { to { opacity: 0.48; } }
@media (prefers-reduced-motion: reduce) { .chart-skeleton span { animation: none; } }
</style>
