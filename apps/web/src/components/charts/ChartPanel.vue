<script setup lang="ts">
import '@/charts/echarts'

import type { EChartsCoreOption } from 'echarts/core'
import VChart from 'vue-echarts'

withDefaults(
  defineProps<{
    title: string
    subtitle: string
    option: EChartsCoreOption
    height?: string
    note?: string
  }>(),
  {
    height: '340px',
    note: '',
  },
)
</script>

<template>
  <section class="chart-panel panel">
    <header class="chart-panel__header">
      <div>
        <h3>{{ title }}</h3>
        <p>{{ subtitle }}</p>
      </div>
    </header>
    <VChart class="chart" :option="option" :style="{ height }" autoresize />
    <footer class="chart-panel__footer">
      <span>{{ note || '真实发布数据 · 收录日期不等于项目发布日期' }}</span>
    </footer>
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

</style>
