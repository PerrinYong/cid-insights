<template>
  <section class="analysis-primer panel" aria-labelledby="analysis-primer-title">
    <header><p class="eyebrow">阅读指南</p><h2 id="analysis-primer-title">从一个项目，到一组有依据的观察</h2><p>项目档案、统计图表和分析报告各自回答不同的问题。</p></header>
    <ol class="analysis-primer__steps">
      <li><span aria-hidden="true">01</span><div><h3>理解项目</h3><p>AI 阅读公开介绍与证据，整理用户、任务、产品机制和技术。事实、推断与未知分别保留。</p><RouterLink to="/projects">查看项目档案 →</RouterLink></div></li>
      <li><span aria-hidden="true">02</span><div><h3>比较样本</h3><p>程序对去重后的项目分类计数，计算占比、时间变化与共现关系，生成可核对的图表。</p><RouterLink to="/analytics/overview">阅读总体统计 →</RouterLink></div></li>
      <li><span aria-hidden="true">03</span><div><h3>解释观察</h3><p>AI 结合冻结统计和代表案例解释变化，同时保留反证与限制。报告中的数字由程序核对。</p><RouterLink to="/reports">阅读分析报告 →</RouterLink></div></li>
    </ol>
    <details class="analysis-primer__terms">
      <summary>读图前，先分清这四件事</summary>
      <dl>
        <div><dt>收录时间 ≠ 发布时间</dt><dd>时间轴记录项目何时进入上游名录。集中补录也可能形成高峰。</dd></div>
        <div><dt>占比 ≠ 市场份额</dt><dd>这里的分母是符合口径的收录项目，没有收入、销量或用户总量。</dd></div>
        <div><dt>百分点 ≠ 增长百分比</dt><dd>例如占比从 20% 到 30%，增加 10 个百分点，相对增幅为 50%。这是读法示例。</dd></div>
        <div><dt>完成分析 ≠ 信息全都已知</dt><dd>一个项目可以已完成分析，但定价、技术实现等信息仍未公开。</dd></div>
      </dl>
    </details>
  </section>
</template>

<style scoped>
.analysis-primer { overflow: hidden; scroll-margin-top: 144px; }
.analysis-primer header { padding: 26px 28px 18px; }
.analysis-primer h2 { margin-bottom: 8px; font-size: 25px; }
.analysis-primer header > p:last-child { margin: 0; color: var(--ink-soft); }
.analysis-primer__steps { display: grid; grid-template-columns: repeat(3,minmax(0,1fr)); margin: 0; padding: 0 28px 24px; list-style: none; }
.analysis-primer__steps li { display: grid; grid-template-columns: 28px 1fr; gap: 12px; padding-right: 24px; }
.analysis-primer__steps li + li { padding-left: 24px; border-left: 1px solid var(--line); }
.analysis-primer__steps span { color: var(--blue); font-family: var(--font-mono); font-size: 13px; }
.analysis-primer h3 { margin: 0 0 8px; font-size: 18px; }
.analysis-primer__steps p { color: var(--ink-soft); font-size: 14px; }
.analysis-primer a { color: var(--blue); font-size: 14px; font-weight: 650; }
.analysis-primer a:hover { text-decoration: underline; }
.analysis-primer__terms { border-top: 1px solid var(--line); background: var(--surface-muted); }
.analysis-primer__terms summary { min-height: 48px; padding: 12px 28px; color: var(--blue); cursor: pointer; font-size: 14px; font-weight: 650; }
.analysis-primer__terms dl { display: grid; grid-template-columns: 1fr 1fr; gap: 20px 32px; margin: 0; padding: 6px 28px 24px; }
.analysis-primer dt { font-size: 14px; font-weight: 700; }
.analysis-primer dd { margin: 4px 0 0; color: var(--ink-soft); font-size: 14px; }
@media (max-width: 760px) {
  .analysis-primer__steps, .analysis-primer__terms dl { grid-template-columns: 1fr; gap: 20px; }
  .analysis-primer__steps li { padding-right: 0; }
  .analysis-primer__steps li + li { padding: 20px 0 0; border-left: 0; border-top: 1px solid var(--line); }
}
</style>
