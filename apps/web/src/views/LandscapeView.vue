<script setup lang="ts">
import type { EChartsCoreOption } from 'echarts/core'

import ChartPanel from '@/components/charts/ChartPanel.vue'
import { frameworkDemoMetadata, userTaskMatrix } from '@/data/framework-demo'

const option: EChartsCoreOption = {
  aria: { show: true },
  tooltip: {
    formatter: (params: unknown) => {
      const heatmapPoint = params as { data: [number, number, number] }
      return `${userTaskMatrix.users[heatmapPoint.data[0]]} × ${userTaskMatrix.tasks[heatmapPoint.data[1]]}: ${heatmapPoint.data[2]}`
    },
  },
  grid: { top: 40, right: 70, bottom: 78, left: 100 },
  xAxis: {
    type: 'category',
    data: userTaskMatrix.users,
    position: 'top',
    axisLine: { lineStyle: { color: '#bbb9b0' } },
    axisTick: { show: false },
    axisLabel: { color: '#4d5a57' },
    splitArea: { show: true },
  },
  yAxis: {
    type: 'category',
    data: userTaskMatrix.tasks,
    inverse: true,
    axisLine: { lineStyle: { color: '#bbb9b0' } },
    axisTick: { show: false },
    axisLabel: { color: '#4d5a57' },
    splitArea: { show: true },
  },
  visualMap: {
    min: 0,
    max: 55,
    orient: 'vertical',
    right: 12,
    top: 'center',
    inRange: { color: ['#f1efe9', '#b9cbee', '#2359c4'] },
    textStyle: { color: '#79837f' },
  },
  series: [
    {
      type: 'heatmap',
      data: userTaskMatrix.values,
      label: { show: true, color: '#17201f' },
      itemStyle: { borderColor: '#fbfaf7', borderWidth: 5, borderRadius: 6 },
    },
  ],
}
</script>

<template>
  <div class="page">
    <header class="page-header">
      <div>
        <p class="eyebrow">Landscape</p>
        <h1 class="page-title">从项目清单，走向需求与产品机制图谱。</h1>
        <p class="page-lede">
          图谱优先使用可解释矩阵。关系网络只展示局部、高置信度邻居，避免大型“毛线团”。
        </p>
      </div>
    </header>

    <div class="demo-notice">{{ frameworkDemoMetadata.notice }}</div>

    <section class="landscape-tabs">
      <button class="landscape-tabs__active" type="button">用户 × 任务</button>
      <button type="button">领域 × 产品形态</button>
      <button type="button">AI 角色 × 工作环节</button>
      <button type="button">能力 × 交付方式</button>
    </section>

    <ChartPanel
      title="用户 × Job To Be Done"
      subtitle="主用户与主任务的交叉分布 · 已审核项目 n=1,176"
      :option="option"
      height="560px"
      note="单元格显示项目数；点击后进入带相同筛选的项目浏览页"
    />

    <section class="matrix-reading">
      <div>
        <p class="eyebrow">How to read</p>
        <h2>颜色表达集中度，数字保留精确查找。</h2>
      </div>
      <p>
        “学生 × 管理知识”是演示数据中的高密度组合；这只能说明收录样本中项目较多，不能直接推断市场需求更大或更容易商业化。
      </p>
    </section>
  </div>
</template>

<style scoped>
.landscape-tabs {
  display: flex;
  overflow-x: auto;
  gap: 8px;
}

.landscape-tabs button {
  padding: 9px 14px;
  border: 1px solid var(--line);
  border-radius: 999px;
  color: var(--ink-soft);
  background: var(--surface);
  white-space: nowrap;
}

.landscape-tabs__active {
  border-color: var(--ink) !important;
  color: #fff !important;
  background: var(--ink) !important;
}

.matrix-reading {
  display: grid;
  grid-template-columns: minmax(260px, 0.7fr) minmax(0, 1.3fr);
  gap: 50px;
  padding: 32px;
  border-left: 3px solid var(--gold);
  background: var(--gold-soft);
}

.matrix-reading h2 {
  margin-bottom: 0;
}

.matrix-reading > p {
  margin-bottom: 0;
  color: var(--ink-soft);
}

@media (max-width: 720px) {
  .matrix-reading {
    grid-template-columns: 1fr;
    gap: 14px;
  }
}
</style>
