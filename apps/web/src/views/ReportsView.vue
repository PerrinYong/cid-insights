<script setup lang="ts">
import { onMounted, ref } from 'vue'

import { loadOverview, type OverviewPayload } from '@/data/serving'

const overview = ref<OverviewPayload>()
const loadError = ref('')

onMounted(async () => {
  try {
    overview.value = await loadOverview()
  } catch (error) {
    loadError.value = error instanceof Error ? error.message : '无法读取报告状态。'
  }
})
</script>

<template>
  <div class="page">
    <header class="page-header">
      <div>
        <p class="eyebrow">Insights & reports</p>
        <h1 class="page-title">用真实项目解释变化，而不是生成泛泛观点。</h1>
        <p class="page-lede">
          报告数字必须来自确定性指标，代表项目必须完成证据审查；当前不会展示框架样稿或虚构专题。
        </p>
      </div>
    </header>

    <div v-if="loadError" class="data-notice" role="alert">{{ loadError }}</div>
    <div v-else-if="overview" class="data-notice">
      已审核分析 n={{ overview.meta.analyzed_sample_size }} · 当前无正式发布报告
    </div>

    <section class="report-empty">
      <div class="report-empty__visual">
        <span>PUBLICATION / PENDING</span>
        <div class="report-empty__shape"></div>
      </div>
      <div class="report-empty__content">
        <p class="eyebrow">Evidence before narrative</p>
        <h2>报告栏目已经定义，内容尚未达到发布门槛。</h2>
        <p>
          当每日项目分析稳定运行并形成足够样本后，将依次发布每日新增观察、周度构成、月度趋势和专题报告。
        </p>
        <div class="report-empty__meta">
          <span>确定性指标</span>
          <span>已审核代表项目</span>
          <span>明确样本限制</span>
        </div>
        <RouterLink class="button button--primary" to="/methodology">查看发布方法</RouterLink>
      </div>
    </section>
  </div>
</template>

<style scoped>
.report-empty {
  display: grid;
  grid-template-columns: minmax(300px, 0.8fr) minmax(0, 1.2fr);
  min-height: 500px;
  overflow: hidden;
  border-radius: var(--radius-lg);
  background: var(--ink);
}

.report-empty__visual {
  position: relative;
  overflow: hidden;
  padding: 28px;
  color: rgb(255 255 255 / 0.7);
  background: linear-gradient(145deg, rgb(35 89 196 / 0.9), rgb(36 69 107 / 0.65));
  font-family: var(--font-mono);
  font-size: 11px;
}

.report-empty__shape {
  position: absolute;
  right: -14%;
  bottom: -12%;
  width: 76%;
  aspect-ratio: 1;
  border: 1px solid rgb(255 255 255 / 0.35);
  border-radius: 50% 8% 50% 50%;
  transform: rotate(24deg);
}

.report-empty__content {
  display: grid;
  align-content: center;
  justify-items: start;
  padding: clamp(32px, 6vw, 84px);
  color: #fff;
}

.report-empty__content .eyebrow {
  color: #9ab9ff;
}

.report-empty h2 {
  margin-bottom: 20px;
  font-size: clamp(34px, 4vw, 54px);
  font-weight: 560;
  line-height: 1.2;
}

.report-empty__content > p:not(.eyebrow) {
  color: rgb(255 255 255 / 0.65);
  font-size: 16px;
}

.report-empty__meta {
  display: flex;
  flex-wrap: wrap;
  gap: 16px;
  margin-block: 18px 30px;
  color: rgb(255 255 255 / 0.55);
  font-family: var(--font-mono);
  font-size: 11px;
}

.report-empty .button--primary {
  border-color: #fff;
  color: var(--ink);
  background: #fff;
}

@media (max-width: 900px) {
  .report-empty {
    grid-template-columns: 1fr;
  }

  .report-empty__visual {
    min-height: 220px;
  }
}
</style>
