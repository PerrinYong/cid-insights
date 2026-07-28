<script setup lang="ts">
import { onMounted, ref } from 'vue'

import EvidenceBadge from '@/components/data/EvidenceBadge.vue'
import { formatGeneratedAt, loadOverview, type OverviewPayload } from '@/data/serving'

const overview = ref<OverviewPayload>()
const loadError = ref('')

onMounted(async () => {
  try {
    overview.value = await loadOverview()
  } catch (error) {
    loadError.value = error instanceof Error ? error.message : '无法读取数据版本。'
  }
})
</script>

<template>
  <div class="page methodology">
    <header class="page-header">
      <div>
        <p class="eyebrow">Methodology</p>
        <h1 class="page-title">可信度不是脚注，<br />而是产品界面的一部分。</h1>
        <p class="page-lede">
          每条分析都保留来源、证据、生成上下文与审核状态；每个指标都保留时间、样本、分母和版本。
        </p>
      </div>
    </header>

    <div v-if="loadError" class="data-notice" role="alert">{{ loadError }}</div>
    <div v-else-if="overview" class="data-notice">
      当前公开样本 n={{ overview.meta.sample_size.toLocaleString('zh-CN') }} ·
      已审核分析 n={{ overview.meta.analyzed_sample_size }} ·
      {{ overview.meta.limitations[0] }}
    </div>

    <section class="method-grid">
      <article class="method-intro">
        <span class="method-intro__step">01</span>
        <p class="eyebrow">Agent understands</p>
        <h2>Agent 负责理解项目。</h2>
        <p>
          Codex / ChatGPT 阅读上游记录、官网、GitHub 与官方文档，形成项目问题、用户、机制、差异和可借鉴点。
        </p>
      </article>
      <article class="method-intro">
        <span class="method-intro__step">02</span>
        <p class="eyebrow">Program computes</p>
        <h2>程序负责校验与计算。</h2>
        <p>
          Schema、身份、标签和证据通过门槛后，确定性程序才计算数量、占比、变化与趋势。
        </p>
      </article>
      <article class="method-intro">
        <span class="method-intro__step">03</span>
        <p class="eyebrow">Product explains</p>
        <h2>产品负责降低理解成本。</h2>
        <p>
          结论、图表、代表项目和限制一起出现，让用户可以从整体变化回到真实项目证据。
        </p>
      </article>
    </section>

    <section class="evidence-system panel">
      <div>
        <p class="eyebrow">Evidence language</p>
        <h2>五种内容，五种语义。</h2>
        <p>界面不使用同一种视觉把所有 Agent 输出包装成事实。</p>
      </div>
      <div class="evidence-system__list">
        <div><EvidenceBadge state="verified" label="已验证事实" /><span>来源直接写明</span></div>
        <div><EvidenceBadge state="code" label="代码证据" /><span>仓库配置或代码明确提供</span></div>
        <div><EvidenceBadge state="verified" label="结构化提取" /><span>程序可可靠提取</span></div>
        <div><EvidenceBadge state="inference" label="分析推断" /><span>依据有限资料推断并显示置信度</span></div>
        <div><EvidenceBadge state="editorial" label="编辑洞察" /><span>对产品意义的解释</span></div>
      </div>
    </section>

    <section class="version-grid">
      <div>
        <span>数据版本</span>
        <strong>{{ overview?.meta.data_version ?? '载入中' }}</strong>
      </div>
      <div>
        <span>分析 Schema</span>
        <strong>2.0</strong>
      </div>
      <div>
        <span>Taxonomy</span>
        <strong>{{ overview?.meta.taxonomy_version ?? '载入中' }}</strong>
      </div>
      <div>
        <span>更新时间</span>
        <strong>
          {{ overview ? formatGeneratedAt(overview.meta.generated_at) : '载入中' }}
        </strong>
      </div>
    </section>
  </div>
</template>

<style scoped>
.methodology {
  max-width: 1180px;
  margin-inline: auto;
}

.method-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 1px;
  background: var(--line);
}

.method-intro {
  position: relative;
  min-height: 360px;
  padding: 28px;
  background: var(--surface);
}

.method-intro__step {
  position: absolute;
  top: 18px;
  right: 22px;
  color: var(--line-strong);
  font-family: var(--font-mono);
  font-size: 32px;
}

.method-intro h2 {
  margin-top: 120px;
  font-size: 26px;
}

.method-intro > p:last-child {
  color: var(--ink-soft);
}

.evidence-system {
  display: grid;
  grid-template-columns: 0.8fr 1.2fr;
  gap: 60px;
  padding: 32px;
}

.evidence-system h2 {
  margin-bottom: 10px;
  font-size: 28px;
}

.evidence-system > div:first-child > p:last-child {
  color: var(--ink-soft);
}

.evidence-system__list {
  display: grid;
}

.evidence-system__list > div {
  display: grid;
  grid-template-columns: 140px 1fr;
  gap: 18px;
  align-items: center;
  padding: 12px 0;
  border-bottom: 1px solid var(--line);
  color: var(--ink-soft);
  font-size: 13px;
}

.version-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 1px;
  background: var(--line);
}

.version-grid > div {
  display: grid;
  min-height: 110px;
  align-content: center;
  padding: 18px;
  background: var(--surface-muted);
}

.version-grid span {
  color: var(--ink-faint);
  font-size: 11px;
}

.version-grid strong {
  font-family: var(--font-mono);
  font-size: 15px;
}

@media (max-width: 800px) {
  .method-grid,
  .evidence-system,
  .version-grid {
    grid-template-columns: 1fr;
  }
}
</style>
