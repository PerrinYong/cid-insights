<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

import DataLoadErrorNotice from '@/components/data/DataLoadErrorNotice.vue'
import DataLoadingNotice from '@/components/data/DataLoadingNotice.vue'
import ProjectCard from '@/components/projects/ProjectCard.vue'
import {
  formatGeneratedAt,
  loadOverview,
  toProjectSummary,
  type OverviewPayload,
} from '@/data/serving'

const overview = ref<OverviewPayload>()
const loadError = ref('')
const analyzedProjects = computed(
  () => overview.value?.highlighted_analyses.map(toProjectSummary) ?? [],
)

async function loadPageData(): Promise<void> {
  loadError.value = ''
  overview.value = undefined
  try {
    overview.value = await loadOverview()
  } catch (error) {
    loadError.value = error instanceof Error ? error.message : '无法读取发现数据。'
  }
}

onMounted(loadPageData)
</script>

<template>
  <div class="page">
    <header class="page-header">
      <div>
        <p class="eyebrow">Discover</p>
        <h1 class="page-title">新增了什么，哪些项目已经值得深入理解？</h1>
        <p class="page-lede">
          发现页只展示完成证据约束研究并通过质量检查的项目；未分析项目仍可在项目库中浏览。
        </p>
      </div>
      <div class="header-stats">
        <span><strong>{{ overview?.meta.sample_size ?? '—' }}</strong> 去重项目</span>
        <span><strong>{{ overview?.meta.analyzed_sample_size ?? '—' }}</strong> 已审核分析</span>
      </div>
    </header>

    <DataLoadErrorNotice
      v-if="loadError"
      :message="loadError"
      @retry="loadPageData"
    />
    <DataLoadingNotice v-else-if="!overview" message="正在读取已审核项目…" />
    <div v-else class="data-notice">
      数据版本 {{ overview.meta.data_version }} ·
      更新于 {{ formatGeneratedAt(overview.meta.generated_at) }}
    </div>

    <section v-if="overview && analyzedProjects.length" class="project-grid">
      <ProjectCard
        v-for="project in analyzedProjects"
        :key="project.id"
        :project="project"
      />
    </section>
    <section v-else-if="overview" class="empty-state panel">
      <p class="eyebrow">No approved analyses</p>
      <h2>尚无达到发布门槛的项目分析。</h2>
      <p>项目仍可在项目库浏览；这里不会用未经验证的自动摘要填充内容。</p>
    </section>
  </div>
</template>

<style scoped>
.header-stats {
  display: flex;
  gap: 20px;
  padding: 12px 0;
}

.header-stats span {
  display: grid;
  color: var(--ink-faint);
  font-size: 11px;
}

.header-stats strong {
  color: var(--ink);
  font-family: var(--font-mono);
  font-size: 24px;
}

.project-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 18px;
}

.empty-state {
  padding: 42px;
}

.empty-state p:last-child {
  color: var(--ink-soft);
}

@media (max-width: 1080px) {
  .project-grid {
    grid-template-columns: 1fr;
  }
}
</style>
