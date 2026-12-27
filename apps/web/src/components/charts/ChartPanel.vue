<script setup lang="ts">
import type { EChartsCoreOption } from 'echarts/core'
import { onBeforeUnmount, onMounted, ref, shallowRef } from 'vue'
import type VChart from 'vue-echarts'

import {
  downloadCsv,
  type CsvColumn,
  type CsvRow,
} from '@/data/csv'

const props = withDefaults(
  defineProps<{
    title: string
    subtitle: string
    option: EChartsCoreOption
    height?: string
    note?: string
    dataColumns?: CsvColumn[]
    dataRows?: CsvRow[]
    downloadName?: string
  }>(),
  {
    height: '340px',
    note: '',
    dataColumns: () => [],
    dataRows: () => [],
    downloadName: 'cid-insights-chart.csv',
  },
)

const dataTableVisible = ref(false)
const plot = ref<HTMLElement>()
const renderer = shallowRef<typeof VChart>()
const failed = ref(false)
let observer: IntersectionObserver | undefined

async function loadPlot() {
  observer?.disconnect()
  failed.value = false
  try {
    const chart = await import('@/charts/renderer')
    renderer.value = chart.default
  } catch {
    failed.value = true
  }
}

onMounted(() => {
  if (!('IntersectionObserver' in window)) return void loadPlot()
  observer = new IntersectionObserver(entries => {
    if (entries.some(entry => entry.isIntersecting)) void loadPlot()
  }, { rootMargin: '600px 0px' })
  if (plot.value) observer.observe(plot.value)
})
onBeforeUnmount(() => observer?.disconnect())

function downloadChartData(): void {
  downloadCsv(props.downloadName, props.dataColumns, props.dataRows)
}
</script>

<template>
  <section class="chart-panel panel">
    <header class="chart-panel__header">
      <div>
        <h3>{{ title }}</h3>
        <p>{{ subtitle }}</p>
      </div>
    </header>
    <div ref="plot" class="chart" :style="{ height }">
      <component :is="renderer" v-if="renderer" :option="option" autoresize />
      <button v-else-if="failed" type="button" @click="loadPlot">图表加载失败，点击重试</button>
    </div>
    <footer class="chart-panel__footer">
      <span>{{ note || '真实发布数据 · 收录日期不等于项目发布日期' }}</span>
      <div v-if="dataRows.length" class="chart-panel__actions">
        <button
          type="button"
          :aria-expanded="dataTableVisible"
          @click="dataTableVisible = !dataTableVisible"
        >
          {{ dataTableVisible ? '收起数据' : '查看数据' }}
        </button>
        <button type="button" @click="downloadChartData">下载 CSV</button>
      </div>
    </footer>
    <div v-if="dataTableVisible && dataRows.length" class="chart-panel__data">
      <table>
        <caption class="sr-only">{{ title }}数据表</caption>
        <thead>
          <tr>
            <th v-for="column in dataColumns" :key="column.key" scope="col">
              {{ column.label }}
            </th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="(row, rowIndex) in dataRows" :key="rowIndex">
            <td v-for="column in dataColumns" :key="column.key">
              {{ row[column.key] ?? '—' }}
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>
</template>

<style scoped>
.chart-panel {
  min-width: 0;
  overflow: hidden;
}

.chart-panel__header {
  display: flex;
  gap: 16px;
  align-items: flex-start;
  justify-content: space-between;
  padding: 18px 20px 0;
}

.chart-panel h3 {
  margin-bottom: 3px;
  font-size: 17px;
  font-weight: 650;
}

.chart-panel p {
  margin-bottom: 0;
  color: var(--ink-faint);
  font-size: 12px;
}

.chart {
  width: 100%;
}

.chart-panel__footer {
  display: flex;
  gap: 12px;
  align-items: center;
  justify-content: space-between;
  min-height: 40px;
  padding: 8px 20px;
  border-top: 1px solid var(--line);
  color: var(--ink-faint);
  font-size: 11px;
}

.chart-panel__actions {
  display: flex;
  flex: 0 0 auto;
  gap: 12px;
}

.chart-panel__actions button {
  padding: 3px 0;
  color: var(--blue);
  background: transparent;
  cursor: pointer;
  font-size: 11px;
  font-weight: 700;
}

.chart-panel__data {
  max-height: 280px;
  overflow: auto;
  border-top: 1px solid var(--line);
}

.chart-panel__data table {
  width: 100%;
  border-collapse: collapse;
}

.chart-panel__data th,
.chart-panel__data td {
  padding: 9px 20px;
  border-bottom: 1px solid var(--line);
  color: var(--ink-soft);
  text-align: left;
  font-size: 11px;
}

.chart-panel__data th {
  position: sticky;
  z-index: 1;
  top: 0;
  color: var(--ink);
  background: var(--surface);
  font-weight: 700;
}

@media (max-width: 560px) {
  .chart-panel__footer {
    align-items: flex-start;
    flex-direction: column;
  }
}

</style>
