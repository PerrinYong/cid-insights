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
      <button class="chart-menu" type="button" aria-label="图表选项">•••</button>
    </header>
    <VChart class="chart" :option="option" :style="{ height }" autoresize />
    <footer class="chart-panel__footer">
      <span>{{ note || '框架演示数据 · 指标口径将在 serving bundle 中提供' }}</span>
      <button type="button">查看数据</button>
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

.chart-menu {
  color: var(--ink-faint);
  background: transparent;
  cursor: pointer;
  letter-spacing: 0.08em;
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

.chart-panel__footer button {
  color: var(--blue);
  background: transparent;
  cursor: pointer;
  font-weight: 650;
}
</style>
