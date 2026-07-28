<script setup lang="ts">
import type { EChartsCoreOption } from 'echarts/core'

import ChartPanel from '@/components/charts/ChartPanel.vue'
import { frameworkDemoMetadata, monthlyProjectTrend } from '@/data/framework-demo'

const trendOption: EChartsCoreOption = {
  aria: { show: true },
  tooltip: { trigger: 'axis' },
  grid: { top: 34, right: 34, bottom: 44, left: 50 },
  xAxis: {
    type: 'category',
    boundaryGap: false,
    data: monthlyProjectTrend.map(([month]) => month),
    axisLine: { lineStyle: { color: '#bbb9b0' } },
    axisTick: { show: false },
    axisLabel: { color: '#79837f', fontSize: 11 },
  },
  yAxis: {
    type: 'value',
    axisLine: { show: false },
    axisTick: { show: false },
    axisLabel: { color: '#79837f', fontSize: 11 },
    splitLine: { lineStyle: { color: '#e7e4dc' } },
  },
  series: [
    {
      type: 'line',
      data: monthlyProjectTrend.map(([, total]) => total),
      showSymbol: false,
      smooth: 0.18,
      lineStyle: { color: '#2359c4', width: 3 },
      areaStyle: { color: 'rgba(35,89,196,.08)' },
    },
  ],
}

const changeOption: EChartsCoreOption = {
  aria: { show: true },
  grid: { top: 18, right: 48, bottom: 35, left: 96 },
  xAxis: {
    type: 'value',
    min: -5,
    max: 12,
    axisLine: { lineStyle: { color: '#17201f' } },
    axisLabel: { formatter: '{value} pp', color: '#79837f' },
    splitLine: { lineStyle: { color: '#e7e4dc' } },
  },
  yAxis: {
    type: 'category',
    inverse: true,
    data: ['本地优先', '桌面工具', 'Agentic', '自托管', '浏览器扩展', '纯生成工具'],
    axisLine: { show: false },
    axisTick: { show: false },
    axisLabel: { color: '#4d5a57' },
  },
  series: [
    {
      type: 'bar',
      data: [9, 6, 5, 4, 2, -3],
      barWidth: 12,
      itemStyle: {
        color: (params: { value: number }) => (params.value >= 0 ? '#2359c4' : '#d3c4aa'),
        borderRadius: 3,
      },
      label: {
        show: true,
        position: 'right',
        formatter: ({ value }: { value: number }) => `${Number(value) > 0 ? '+' : ''}${value} pp`,
        color: '#17201f',
      },
    },
  ],
}
</script>

<template>
  <div class="page">
    <header class="page-header">
      <div>
        <p class="eyebrow">Trends</p>
        <h1 class="page-title">变化比总量更值得解释。</h1>
        <p class="page-lede">
          趋势页面只展示确定性计算结果，并把每个变化连接回代表项目、时间窗口、样本和限制。
        </p>
      </div>
      <div class="period-switch">
        <button class="period-switch__active" type="button">近 12 个月</button>
        <button type="button">近 24 个月</button>
        <button type="button">全部</button>
      </div>
    </header>

    <div class="demo-notice">{{ frameworkDemoMetadata.notice }}</div>

    <section class="trend-callout">
      <span class="trend-callout__number">+9<span>pp</span></span>
      <div>
        <p class="eyebrow">Largest mix shift</p>
        <h2>本地优先项目的收录占比，在相邻 90 天窗口中变化最明显。</h2>
        <p>最近窗口 18 / 86；对照窗口 9 / 75。仅反映上游收录样本，不代表市场规模。</p>
      </div>
    </section>

    <div class="chart-grid">
      <ChartPanel
        class="span-7"
        title="每月项目收录量"
        subtitle="按上游收录月份 · 2025-08 至 2026-07 · n=960"
        :option="trendOption"
      />
      <ChartPanel
        class="span-5"
        title="主题占比变化"
        subtitle="最近 90 天 vs 前 90 天 · 百分点变化"
        :option="changeOption"
      />
    </div>

    <section class="evidence-list panel">
      <div class="section-heading">
        <div>
          <p class="eyebrow">Representative evidence</p>
          <h2>支撑“本地优先”变化的代表项目</h2>
        </div>
      </div>
      <div class="evidence-row">
        <strong>Local Agent Desk</strong>
        <span>本地 Agent 工作流</span>
        <span>5 条已验证证据</span>
        <RouterLink to="/projects/local-agent-desk">查看分析 →</RouterLink>
      </div>
      <div class="evidence-row">
        <strong>Private Note AI</strong>
        <span>离线知识处理</span>
        <span>4 条已验证证据</span>
        <RouterLink to="/projects/local-agent-desk">查看分析 →</RouterLink>
      </div>
    </section>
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
  border-top: 3px solid var(--blue);
  background: var(--surface);
}

.trend-callout__number {
  font-family: var(--font-mono);
  font-size: 64px;
  letter-spacing: -0.08em;
}

.trend-callout__number span {
  margin-left: 4px;
  color: var(--ink-faint);
  font-size: 18px;
}

.trend-callout h2 {
  margin-bottom: 10px;
  font-size: 25px;
}

.trend-callout p:last-child {
  margin-bottom: 0;
  color: var(--ink-soft);
}

.evidence-list {
  padding: 22px;
}

.evidence-row {
  display: grid;
  grid-template-columns: minmax(170px, 1fr) 1fr 1fr auto;
  gap: 18px;
  padding: 14px 0;
  border-top: 1px solid var(--line);
  color: var(--ink-soft);
  font-size: 13px;
}

.evidence-row a {
  color: var(--blue);
  font-weight: 650;
}

@media (max-width: 720px) {
  .trend-callout {
    grid-template-columns: 1fr;
  }

  .evidence-row {
    grid-template-columns: 1fr;
  }
}
</style>
