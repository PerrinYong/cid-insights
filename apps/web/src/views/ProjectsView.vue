<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import StatusPill from '@/components/data/StatusPill.vue'
import {
  loadProjects,
  toProjectSummary,
  type ProjectIndexPayload,
  type ServingProject,
} from '@/data/serving'

type AnalysisFilter = 'all' | 'approved' | 'not_analyzed'

const route = useRoute()
const router = useRouter()
const projectIndex = ref<ProjectIndexPayload>()
const loadError = ref('')
const query = ref(typeof route.query.q === 'string' ? route.query.q : '')
const analysisFilter = ref<AnalysisFilter>(
  route.query.analysis === 'approved' || route.query.analysis === 'not_analyzed'
    ? route.query.analysis
    : 'all',
)
const page = ref(1)
const pageSize = 50

onMounted(async () => {
  try {
    projectIndex.value = await loadProjects()
  } catch (error) {
    loadError.value = error instanceof Error ? error.message : '无法读取项目数据。'
  }
})

watch([query, analysisFilter], () => {
  page.value = 1
  void router.replace({
    query: {
      ...(query.value ? { q: query.value } : {}),
      ...(analysisFilter.value !== 'all' ? { analysis: analysisFilter.value } : {}),
    },
  })
})

function searchableText(project: ServingProject): string {
  return [
    project.project_name,
    project.developer_name,
    project.one_sentence,
    project.primary_domain,
    ...project.user_tags,
    ...project.product_forms,
    ...project.capability_tags,
  ]
    .filter(Boolean)
    .join(' ')
    .toLocaleLowerCase('zh-CN')
}

const filteredProjects = computed(() => {
  const normalizedQuery = query.value.trim().toLocaleLowerCase('zh-CN')
  return (projectIndex.value?.projects ?? []).filter((project) => {
    const matchesAnalysis =
      analysisFilter.value === 'all' || project.analysis_status === analysisFilter.value
    const matchesQuery = !normalizedQuery || searchableText(project).includes(normalizedQuery)
    return matchesAnalysis && matchesQuery
  })
})

const pageCount = computed(() => Math.max(1, Math.ceil(filteredProjects.value.length / pageSize)))
const visibleProjects = computed(() =>
  filteredProjects.value
    .slice((page.value - 1) * pageSize, page.value * pageSize)
    .map((project) => ({ project, summary: toProjectSummary(project) })),
)
</script>

<template>
  <div class="page">
    <header class="page-header">
      <div>
        <p class="eyebrow">Projects</p>
        <h1 class="page-title">从真实收录记录查找项目。</h1>
        <p class="page-lede">
          所有项目均来自固定上游快照；完成 Agent 研究的项目会额外显示用户、机制、证据和分析状态。
        </p>
      </div>
    </header>

    <div v-if="loadError" class="data-notice" role="alert">{{ loadError }}</div>
    <div v-else-if="!projectIndex" class="data-notice" aria-live="polite">正在读取项目索引…</div>
    <div v-else class="data-notice">
      {{ projectIndex.meta.sample_size.toLocaleString('zh-CN') }} 个去重项目 ·
      {{ projectIndex.meta.analyzed_sample_size }} 个已完成分析 ·
      revision {{ projectIndex.meta.source_revision.slice(0, 8) }}
    </div>

    <section class="explorer panel">
      <div class="explorer__toolbar">
        <label class="search">
          <span aria-hidden="true">⌕</span>
          <span class="sr-only">搜索项目</span>
          <input v-model="query" type="search" placeholder="搜索项目、开发者、说明或标签…" />
        </label>
        <button
          class="button"
          :class="{ 'button--active': analysisFilter === 'all' }"
          type="button"
          @click="analysisFilter = 'all'"
        >
          全部
        </button>
        <button
          class="button"
          :class="{ 'button--active': analysisFilter === 'approved' }"
          type="button"
          @click="analysisFilter = 'approved'"
        >
          已分析
        </button>
        <button
          class="button"
          :class="{ 'button--active': analysisFilter === 'not_analyzed' }"
          type="button"
          @click="analysisFilter = 'not_analyzed'"
        >
          待分析
        </button>
      </div>

      <div class="explorer__summary">
        <span>找到 <strong>{{ filteredProjects.length.toLocaleString('zh-CN') }}</strong> 个项目</span>
        <span>第 {{ page }} / {{ pageCount }} 页</span>
        <div class="pagination">
          <button type="button" :disabled="page <= 1" @click="page -= 1">上一页</button>
          <button type="button" :disabled="page >= pageCount" @click="page += 1">下一页</button>
        </div>
      </div>

      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>项目与说明</th>
              <th>领域</th>
              <th>产品形态</th>
              <th>AI 角色</th>
              <th>状态</th>
              <th>分析状态</th>
              <th>收录时间</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="{ project, summary } in visibleProjects" :key="project.project_id">
              <td>
                <RouterLink :to="`/projects/${project.project_id}`">
                  <strong>{{ project.project_name }}</strong>
                  <span>{{ project.one_sentence || '上游未提供项目说明。' }}</span>
                </RouterLink>
              </td>
              <td>{{ summary.domain }}</td>
              <td><span class="chip">{{ summary.form }}</span></td>
              <td>{{ summary.aiRole }}</td>
              <td>{{ summary.status }}</td>
              <td><StatusPill :state="summary.analysisState" /></td>
              <td class="mono">{{ project.collected_on ?? '未知' }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>
  </div>
</template>

<style scoped>
.explorer {
  overflow: hidden;
}

.explorer__toolbar {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  padding: 16px;
  border-bottom: 1px solid var(--line);
}

.search {
  display: flex;
  min-width: min(420px, 100%);
  min-height: 40px;
  gap: 8px;
  align-items: center;
  padding: 0 13px;
  border: 1px solid var(--line-strong);
  border-radius: 999px;
  background: var(--surface-strong);
}

.search input {
  width: 100%;
  border: 0;
  outline: 0;
  background: transparent;
}

.button--active {
  border-color: var(--ink);
  color: #fff;
  background: var(--ink);
}

.explorer__summary {
  display: flex;
  gap: 18px;
  align-items: center;
  padding: 10px 18px;
  color: var(--ink-faint);
  background: var(--surface-muted);
  font-size: 12px;
}

.pagination {
  display: flex;
  gap: 8px;
  margin-left: auto;
}

.pagination button {
  color: var(--blue);
  background: transparent;
}

.pagination button:disabled {
  color: var(--ink-faint);
  cursor: not-allowed;
}

.table-wrap {
  overflow-x: auto;
}

table {
  width: 100%;
  min-width: 1050px;
  border-collapse: collapse;
}

th,
td {
  padding: 16px 18px;
  border-bottom: 1px solid var(--line);
  text-align: left;
  vertical-align: top;
}

th {
  color: var(--ink-faint);
  font-size: 11px;
  font-weight: 650;
}

td {
  color: var(--ink-soft);
  font-size: 13px;
}

td:first-child {
  width: 38%;
}

td:first-child strong,
td:first-child span {
  display: block;
}

td:first-child strong {
  margin-bottom: 5px;
  color: var(--ink);
  font-size: 15px;
}

td:first-child span {
  display: -webkit-box;
  overflow: hidden;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
}

tbody tr:hover {
  background: #fff;
}

.mono {
  font-family: var(--font-mono);
  font-size: 11px;
}
</style>
