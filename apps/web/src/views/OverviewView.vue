<script setup lang="ts">
import type { EChartsCoreOption } from 'echarts/core'

import ChartPanel from '@/components/charts/ChartPanel.vue'
import MetricCard from '@/components/data/MetricCard.vue'
import ProjectCard from '@/components/projects/ProjectCard.vue'
import {
  domainProjectRanking,
  frameworkDemoMetadata,
  monthlyProjectTrend,
  overviewMetrics,
  projectSummaries,
  reportSummaries,
  userTaskMatrix,
} from '@/data/framework-demo'

const axisStyle = {
  axisLine: { lineStyle: { color: '#bbb9b0' } },
  axisTick: { show: false },
  axisLabel: { color: '#79837f', fontSize: 11 },
}

const trendOption: EChartsCoreOption = {
  aria: {
    show: true,
    description:
      '框架演示折线图，显示 2025 年 8 月到 2026 年 7 月项目收录量和其中 AI 核心项目数量。',
  },
  animationDuration: 500,
  tooltip: { trigger: 'axis', valueFormatter: (value: unknown) => `${value} 个项目` },
  legend: {
    top: 8,
    right: 18,
    textStyle: { color: '#4d5a57', fontSize: 11 },
    itemWidth: 14,
    itemHeight: 3,
  },
  grid: { top: 58, right: 30, bottom: 42, left: 48 },
  xAxis: {
    type: 'category',
    data: monthlyProjectTrend.map(([month]) => month),
    boundaryGap: false,
    ...axisStyle,
  },
  yAxis: {
    type: 'value',
    min: 0,
    splitLine: { lineStyle: { color: '#e7e4dc' } },
    ...axisStyle,
  },
  series: [
    {
      name: '全部收录',
      type: 'line',
      data: monthlyProjectTrend.map(([, total]) => total),
      showSymbol: false,
      lineStyle: { color: '#2359c4', width: 2.5 },
      itemStyle: { color: '#2359c4' },
      areaStyle: { color: 'rgba(35,89,196,.08)' },
    },
    {
      name: 'AI 为核心',
      type: 'line',
      data: monthlyProjectTrend.map(([, , ai]) => ai),
      showSymbol: false,
      lineStyle: { color: '#a96c13', width: 2, type: 'dashed' },
      itemStyle: { color: '#a96c13' },
    },
  ],
}

const rankOption: EChartsCoreOption = {
  aria: {
    show: true,
    description: '框架演示水平条形图，按收录项目数量展示六个领域。',
  },
  animationDuration: 500,
  tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
  grid: { top: 24, right: 48, bottom: 34, left: 82 },
  xAxis: {
    type: 'value',
    splitLine: { lineStyle: { color: '#e7e4dc' } },
    ...axisStyle,
  },
  yAxis: {
    type: 'category',
    inverse: true,
    data: domainProjectRanking.map(([label]) => label),
    ...axisStyle,
  },
  series: [
    {
      type: 'bar',
      data: domainProjectRanking.map(([, value]) => value),
      barWidth: 14,
      itemStyle: { color: '#2359c4', borderRadius: [0, 3, 3, 0] },
      label: {
        show: true,
        position: 'right',
        color: '#17201f',
        fontFamily: 'monospace',
        fontSize: 11,
      },
    },
  ],
}

const heatmapOption: EChartsCoreOption = {
  aria: {
    show: true,
    description: '框架演示热力矩阵，交叉展示五类用户与五种用户任务。',
  },
  animationDuration: 500,
  tooltip: {
    position: 'top',
    formatter: (params: unknown) => {
      const heatmapPoint = params as { data: [number, number, number] }
      return `${userTaskMatrix.users[heatmapPoint.data[0]]} × ${userTaskMatrix.tasks[heatmapPoint.data[1]]}<br>${heatmapPoint.data[2]} 个项目`
    },
  },
  grid: { top: 28, right: 36, bottom: 70, left: 84 },
  xAxis: {
    type: 'category',
    data: userTaskMatrix.users,
    splitArea: { show: true },
    ...axisStyle,
  },
  yAxis: {
    type: 'category',
    data: userTaskMatrix.tasks,
    splitArea: { show: true },
    ...axisStyle,
  },
  visualMap: {
    min: 0,
    max: 55,
    calculable: false,
    orient: 'horizontal',
    left: 'center',
    bottom: 4,
    inRange: { color: ['#f1efe9', '#c8d6f2', '#2359c4'] },
    textStyle: { color: '#79837f', fontSize: 10 },
  },
  series: [
    {
      type: 'heatmap',
      data: userTaskMatrix.values,
      label: { show: true, color: '#17201f', fontSize: 10 },
      itemStyle: { borderColor: '#fbfaf7', borderWidth: 4, borderRadius: 5 },
      emphasis: { itemStyle: { borderColor: '#17201f', borderWidth: 1 } },
    },
  ],
}
</script>

<template>
  <div class="page overview">
    <div class="demo-notice">{{ frameworkDemoMetadata.notice }}</div>

    <section class="hero">
      <div class="hero__copy">
        <p class="eyebrow">Chinese Independent Developer Insights</p>
        <h1>看见项目，也看见<br />项目背后的需求与趋势。</h1>
        <p>
          把公开项目资料转化为可追踪、可比较、可用于行动的产品与技术洞察。
        </p>
        <div class="hero__actions">
          <RouterLink class="button button--primary" to="/discover">浏览今日发现</RouterLink>
          <RouterLink class="button" to="/methodology">了解数据方法</RouterLink>
        </div>
      </div>
      <aside class="signal">
        <span class="signal__index">01 / 本期观察</span>
        <p class="signal__label">值得继续验证的弱信号</p>
        <h2>本地优先正在从部署选项，变成产品价值主张。</h2>
        <p class="signal__evidence">
          最近 90 天演示样本中，本地优先项目占比由
          <strong>12%</strong> 上升至 <strong>21%</strong>。
        </p>
        <div class="signal__footer">
          <span>18 个项目 · +9 个百分点</span>
          <RouterLink to="/trends">查看证据 →</RouterLink>
        </div>
      </aside>
    </section>

    <section aria-label="数据概览" class="metrics-strip">
      <MetricCard
        v-for="metric in overviewMetrics"
        :key="metric.label"
        :metric="metric"
      />
    </section>

    <section>
      <div class="section-heading">
        <div>
          <p class="eyebrow">Daily research</p>
          <h2>今日值得关注的新增项目</h2>
          <p>先理解单个项目，再把项目连接为可验证的模式。</p>
        </div>
        <RouterLink class="text-link" to="/discover">查看全部今日发现 →</RouterLink>
      </div>
      <div class="project-grid">
        <ProjectCard
          v-for="project in projectSummaries"
          :key="project.id"
          :project="project"
        />
      </div>
    </section>

    <section>
      <div class="section-heading">
        <div>
          <p class="eyebrow">Movement & structure</p>
          <h2>最近发生了什么变化</h2>
          <p>每项变化同时保留数量、占比、对照窗口与项目证据。</p>
        </div>
      </div>
      <div class="chart-grid">
        <ChartPanel
          class="span-7"
          title="项目收录与 AI 核心项目"
          subtitle="按月 · 最近 12 个月 · 演示样本 n=960"
          :option="trendOption"
        />
        <ChartPanel
          class="span-5"
          title="当前领域构成"
          subtitle="去重项目数量 · 排序显示前 6 个领域"
          :option="rankOption"
        />
        <ChartPanel
          class="span-12"
          title="用户 × 用户任务"
          subtitle="已审核的主用户与主 Job To Be Done · 单元格为项目数"
          :option="heatmapOption"
          height="390px"
          note="点击单元格应进入对应项目集合；当前仅实现视觉与数据契约"
        />
      </div>
    </section>

    <section>
      <div class="section-heading">
        <div>
          <p class="eyebrow">Editorial insights</p>
          <h2>最新洞察与报告</h2>
          <p>统计数字由程序生成，解释由经过证据约束的编辑流程完成。</p>
        </div>
        <RouterLink class="text-link" to="/reports">进入洞察库 →</RouterLink>
      </div>
      <div class="report-list panel">
        <article v-for="report in reportSummaries" :key="report.title">
          <div class="report-list__meta">
            <span>{{ report.type }}</span>
            <time>{{ report.period }}</time>
          </div>
          <div>
            <h3>{{ report.title }}</h3>
            <p>{{ report.description }}</p>
          </div>
          <span class="chip">{{ report.status }}</span>
          <RouterLink to="/reports" aria-label="查看报告">↗</RouterLink>
        </article>
      </div>
    </section>
  </div>
</template>

<style scoped>
.overview {
  padding-top: 18px;
}

.hero {
  display: grid;
  min-height: 480px;
  grid-template-columns: minmax(0, 1.15fr) minmax(360px, 0.85fr);
  gap: clamp(28px, 6vw, 90px);
  align-items: center;
  padding: clamp(42px, 7vw, 92px) clamp(0px, 3vw, 42px);
}

.hero__copy h1 {
  max-width: 800px;
  margin-bottom: 22px;
  font-size: clamp(44px, 6vw, 82px);
  font-weight: 570;
  letter-spacing: -0.065em;
  line-height: 1.04;
}

.hero__copy > p:not(.eyebrow) {
  max-width: 620px;
  color: var(--ink-soft);
  font-size: 19px;
}

.hero__actions {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin-top: 30px;
}

.signal {
  position: relative;
  padding: 28px;
  border-top: 3px solid var(--blue);
  border-bottom: 1px solid var(--line-strong);
  background:
    linear-gradient(135deg, transparent 0 77%, rgb(35 89 196 / 0.06) 77%),
    var(--surface);
  box-shadow: var(--shadow-float);
}

.signal__index {
  display: block;
  margin-bottom: 60px;
  color: var(--blue);
  font-family: var(--font-mono);
  font-size: 11px;
  font-weight: 700;
}

.signal__label {
  margin-bottom: 10px;
  color: var(--ink-faint);
  font-size: 12px;
}

.signal h2 {
  margin-bottom: 22px;
  font-size: clamp(25px, 3vw, 38px);
  font-weight: 600;
  line-height: 1.25;
}

.signal__evidence {
  color: var(--ink-soft);
}

.signal__evidence strong {
  color: var(--ink);
  font-family: var(--font-mono);
}

.signal__footer {
  display: flex;
  gap: 16px;
  justify-content: space-between;
  margin-top: 30px;
  padding-top: 14px;
  border-top: 1px solid var(--line);
  color: var(--ink-faint);
  font-size: 11px;
}

.signal__footer a {
  color: var(--blue);
  font-weight: 700;
}

.metrics-strip {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  border-top: 1px solid var(--line);
  border-bottom: 1px solid var(--line);
}

.metrics-strip > * + * {
  border-left: 1px solid var(--line);
}

.project-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 18px;
}

.report-list {
  overflow: hidden;
}

.report-list article {
  display: grid;
  grid-template-columns: 130px minmax(0, 1fr) auto 24px;
  gap: 22px;
  align-items: center;
  min-height: 112px;
  padding: 20px 22px;
}

.report-list article + article {
  border-top: 1px solid var(--line);
}

.report-list__meta {
  display: grid;
  color: var(--ink-faint);
  font-family: var(--font-mono);
  font-size: 11px;
}

.report-list__meta span {
  color: var(--blue);
  font-weight: 700;
}

.report-list h3 {
  margin-bottom: 4px;
  font-size: 17px;
}

.report-list p {
  margin-bottom: 0;
  color: var(--ink-soft);
  font-size: 13px;
}

@media (max-width: 1080px) {
  .hero {
    grid-template-columns: 1fr;
  }

  .metrics-strip {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }

  .metrics-strip > * {
    border-bottom: 1px solid var(--line);
  }

  .project-grid {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 680px) {
  .hero {
    min-height: 0;
    padding-block: 34px;
  }

  .hero__copy h1 {
    font-size: 46px;
  }

  .signal__index {
    margin-bottom: 32px;
  }

  .metrics-strip {
    grid-template-columns: 1fr 1fr;
  }

  .metrics-strip > * + * {
    border-left: 0;
  }

  .report-list article {
    grid-template-columns: 1fr auto;
  }

  .report-list__meta,
  .report-list article > div:nth-child(2) {
    grid-column: 1 / -1;
  }
}
</style>
