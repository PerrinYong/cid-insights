<script setup lang="ts">
import { onMounted, ref } from 'vue'

import { loadOverview, type OverviewPayload } from '@/data/serving'

const overview = ref<OverviewPayload>()
const loadError = ref('')

onMounted(async () => {
  try {
    overview.value = await loadOverview()
  } catch (error) {
    loadError.value = error instanceof Error ? error.message : '无法读取图谱数据。'
  }
})
</script>

<template>
  <div class="page">
    <header class="page-header">
      <div>
        <p class="eyebrow">Landscape</p>
        <h1 class="page-title">从项目清单，走向需求与产品机制图谱。</h1>
        <p class="page-lede">
          图谱只使用通过质量审查的用户、任务、能力和产品形态标签，不从项目名称猜测关系。
        </p>
      </div>
    </header>

    <div v-if="loadError" class="data-notice" role="alert">{{ loadError }}</div>
    <div v-else-if="overview" class="data-notice">
      当前已审核分析 n={{ overview.meta.analyzed_sample_size }} ·
      最低发布门槛为每个可解释单元格 5 个项目
    </div>

    <section class="landscape-empty panel">
      <span class="landscape-empty__index">MATRIX / PENDING</span>
      <div>
        <p class="eyebrow">Sample guardrail</p>
        <h2>用户 × Job To Be Done 图谱尚未达到发布门槛。</h2>
        <p>
          当前仅有 {{ overview?.meta.analyzed_sample_size ?? 0 }} 个项目具备审核后的语义标签。
          为避免单项目被误读为生态结构，矩阵、关系图与关联强度暂不渲染。
        </p>
        <RouterLink class="button" to="/discover">查看已分析项目</RouterLink>
      </div>
    </section>

    <section class="matrix-reading">
      <div>
        <p class="eyebrow">Planned views</p>
        <h2>达到样本门槛后将开放四类可解释图谱。</h2>
      </div>
      <ul>
        <li>用户 × Job To Be Done</li>
        <li>领域 × 产品形态</li>
        <li>AI 角色 × 工作环节</li>
        <li>核心能力 × 交付方式</li>
      </ul>
    </section>
  </div>
</template>

<style scoped>
.landscape-empty {
  display: grid;
  min-height: 480px;
  grid-template-columns: 0.7fr 1.3fr;
  gap: 50px;
  align-items: center;
  padding: clamp(30px, 6vw, 72px);
  border-top: 3px solid var(--gold);
}

.landscape-empty__index {
  color: var(--line-strong);
  font-family: var(--font-mono);
  font-size: clamp(28px, 5vw, 68px);
}

.landscape-empty h2 {
  margin-bottom: 14px;
  font-size: clamp(28px, 4vw, 46px);
}

.landscape-empty p {
  color: var(--ink-soft);
}

.matrix-reading {
  display: grid;
  grid-template-columns: minmax(260px, 0.9fr) minmax(0, 1.1fr);
  gap: 50px;
  padding: 32px;
  border-left: 3px solid var(--blue);
  background: var(--blue-soft);
}

.matrix-reading ul {
  margin: 0;
  color: var(--ink-soft);
}

@media (max-width: 720px) {
  .landscape-empty,
  .matrix-reading {
    grid-template-columns: 1fr;
    gap: 18px;
  }
}
</style>
