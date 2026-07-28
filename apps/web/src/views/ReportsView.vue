<script setup lang="ts">
import { frameworkDemoMetadata, reportSummaries } from '@/data/framework-demo'
</script>

<template>
  <div class="page">
    <header class="page-header">
      <div>
        <p class="eyebrow">Insights & reports</p>
        <h1 class="page-title">用真实项目解释变化，而不是生成泛泛观点。</h1>
        <p class="page-lede">
          日报、周报由固定模板组装；月度与专题允许 Agent 编辑，但只能使用已计算指标和已审核项目分析。
        </p>
      </div>
    </header>

    <div class="demo-notice">{{ frameworkDemoMetadata.notice }}</div>

    <section class="featured-report">
      <div class="featured-report__visual">
        <span>FIELD NOTE / 07</span>
        <div class="featured-report__shape"></div>
      </div>
      <div class="featured-report__content">
        <p class="eyebrow">Featured topic</p>
        <h2>本地优先不是部署方式，<br />而是产品边界。</h2>
        <p>
          从隐私承诺、交付成本、离线体验与 Agent 可控性四个角度，连接近期代表项目。
        </p>
        <div class="featured-report__meta">
          <span>7 分钟阅读</span>
          <span>18 个项目</span>
          <span>36 条项目证据</span>
        </div>
        <button class="button button--primary" type="button">阅读框架样稿</button>
      </div>
    </section>

    <section>
      <div class="section-heading">
        <div>
          <p class="eyebrow">Publication cadence</p>
          <h2>持续更新</h2>
        </div>
      </div>
      <div class="report-cards">
      <article v-for="(report, index) in reportSummaries" :key="report.title">
          <span class="report-cards__index">0{{ index + 1 }}</span>
          <div class="report-cards__meta">
            <span>{{ report.type }}</span>
            <time>{{ report.period }}</time>
          </div>
          <h3>{{ report.title }}</h3>
          <p>{{ report.description }}</p>
          <footer>
            <span class="chip">{{ report.status }}</span>
            <button type="button">打开 →</button>
          </footer>
        </article>
      </div>
    </section>
  </div>
</template>

<style scoped>
.featured-report {
  display: grid;
  grid-template-columns: minmax(300px, 0.8fr) minmax(0, 1.2fr);
  min-height: 500px;
  overflow: hidden;
  border-radius: var(--radius-lg);
  background: var(--ink);
}

.featured-report__visual {
  position: relative;
  overflow: hidden;
  padding: 28px;
  color: rgb(255 255 255 / 0.7);
  background:
    linear-gradient(145deg, rgb(35 89 196 / 0.9), rgb(36 69 107 / 0.65)),
    var(--blue);
  font-family: var(--font-mono);
  font-size: 11px;
}

.featured-report__shape {
  position: absolute;
  right: -14%;
  bottom: -12%;
  width: 76%;
  aspect-ratio: 1;
  border: 1px solid rgb(255 255 255 / 0.35);
  border-radius: 50% 8% 50% 50%;
  transform: rotate(24deg);
}

.featured-report__shape::before,
.featured-report__shape::after {
  position: absolute;
  border: 1px solid rgb(255 255 255 / 0.24);
  border-radius: inherit;
  content: '';
  inset: 14%;
}

.featured-report__shape::after {
  inset: 31%;
}

.featured-report__content {
  display: grid;
  align-content: center;
  justify-items: start;
  padding: clamp(32px, 6vw, 84px);
  color: #fff;
}

.featured-report__content .eyebrow {
  color: #9ab9ff;
}

.featured-report h2 {
  margin-bottom: 20px;
  font-size: clamp(34px, 4vw, 54px);
  font-weight: 560;
  line-height: 1.2;
}

.featured-report__content > p:not(.eyebrow) {
  color: rgb(255 255 255 / 0.65);
  font-size: 16px;
}

.featured-report__meta {
  display: flex;
  flex-wrap: wrap;
  gap: 16px;
  margin-block: 18px 30px;
  color: rgb(255 255 255 / 0.55);
  font-family: var(--font-mono);
  font-size: 11px;
}

.featured-report .button--primary {
  border-color: #fff;
  color: var(--ink);
  background: #fff;
}

.report-cards {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 18px;
}

.report-cards article {
  display: grid;
  min-height: 330px;
  padding: 22px;
  border-top: 3px solid var(--blue);
  background: var(--surface);
  box-shadow: var(--shadow-soft);
}

.report-cards__index {
  justify-self: end;
  color: var(--line-strong);
  font-family: var(--font-mono);
  font-size: 28px;
}

.report-cards__meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  color: var(--ink-faint);
  font-family: var(--font-mono);
  font-size: 11px;
}

.report-cards h3 {
  align-self: end;
  margin-bottom: 10px;
  font-size: 22px;
}

.report-cards p {
  color: var(--ink-soft);
}

.report-cards footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding-top: 14px;
  border-top: 1px solid var(--line);
}

.report-cards button {
  color: var(--blue);
  background: transparent;
  font-weight: 650;
}

@media (max-width: 900px) {
  .featured-report {
    grid-template-columns: 1fr;
  }

  .featured-report__visual {
    min-height: 240px;
  }

  .report-cards {
    grid-template-columns: 1fr;
  }
}
</style>
