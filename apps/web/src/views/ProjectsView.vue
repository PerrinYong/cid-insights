<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import StatusPill from '@/components/data/StatusPill.vue'
import { downloadCsv } from '@/data/csv'
import {
  labelDimensionValue,
  loadProjects,
  toProjectSummary,
  type ProjectIndexPayload,
  type ServingProject,
} from '@/data/serving'

type AnalysisFilter = 'all' | 'approved' | 'stale' | 'not_analyzed'

const route = useRoute()
const router = useRouter()
const projectIndex = ref<ProjectIndexPayload>()
const loadError = ref('')
const query = ref(typeof route.query.q === 'string' ? route.query.q : '')
const analysisFilter = ref<AnalysisFilter>(
  route.query.analysis === 'approved' ||
  route.query.analysis === 'stale' ||
  route.query.analysis === 'not_analyzed'
    ? route.query.analysis
    : 'all',
)
const domainFilter = ref(typeof route.query.domain === 'string' ? route.query.domain : '')
const userFilter = ref(typeof route.query.user === 'string' ? route.query.user : '')
const jtbdFilter = ref(typeof route.query.jtbd === 'string' ? route.query.jtbd : '')
const formFilter = ref(typeof route.query.form === 'string' ? route.query.form : '')
const aiRoleFilter = ref(typeof route.query.ai === 'string' ? route.query.ai : '')
const page = ref(1)
const pageSize = 50
const projectExportColumns = [
  { key: 'project_id', label: '项目 ID' },
  { key: 'project_name', label: '项目名称' },
  { key: 'developer_name', label: '开发者' },
  { key: 'primary_url', label: '项目地址' },
  { key: 'status', label: '项目状态' },
  { key: 'analysis_status', label: '分析状态' },
  { key: 'collected_on', label: '收录日期' },
  { key: 'primary_domain', label: '主领域' },
  { key: 'primary_jtbd', label: '主要用户任务' },
  { key: 'target_users', label: '目标用户' },
  { key: 'product_forms', label: '产品形态' },
  { key: 'ai_role', label: 'AI 角色' },
  { key: 'one_sentence', label: '一句话说明' },
]

onMounted(async () => {
  try {
    projectIndex.value = await loadProjects()
  } catch (error) {
    loadError.value = error instanceof Error ? error.message : '无法读取项目数据。'
  }
})

watch(
  [
    query,
    analysisFilter,
    domainFilter,
    userFilter,
    jtbdFilter,
    formFilter,
    aiRoleFilter,
  ],
  () => {
    page.value = 1
    void router.replace({
      query: {
        ...(query.value ? { q: query.value } : {}),
        ...(analysisFilter.value !== 'all' ? { analysis: analysisFilter.value } : {}),
        ...(domainFilter.value ? { domain: domainFilter.value } : {}),
        ...(userFilter.value ? { user: userFilter.value } : {}),
        ...(jtbdFilter.value ? { jtbd: jtbdFilter.value } : {}),
        ...(formFilter.value ? { form: formFilter.value } : {}),
        ...(aiRoleFilter.value ? { ai: aiRoleFilter.value } : {}),
      },
    })
  },
)

function searchableText(project: ServingProject): string {
  return [
    project.project_name,
    project.developer_name,
    project.one_sentence,
    project.primary_domain,
    project.primary_jtbd,
    ...project.user_tags,
    ...project.product_forms,
    ...project.capability_tags,
    ...project.delivery_modes,
    ...project.technology_tags,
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
    const matchesDomain =
      !domainFilter.value || project.primary_domain === domainFilter.value
    const matchesUser = !userFilter.value || project.user_tags.includes(userFilter.value)
    const matchesJtbd = !jtbdFilter.value || project.primary_jtbd === jtbdFilter.value
    const matchesForm =
      !formFilter.value || project.product_forms.includes(formFilter.value)
    const matchesAiRole = !aiRoleFilter.value || project.ai_role === aiRoleFilter.value
    return (
      matchesAnalysis &&
      matchesQuery &&
      matchesDomain &&
      matchesUser &&
      matchesJtbd &&
      matchesForm &&
      matchesAiRole
    )
  })
})

function availableValues(
  selectValues: (project: ServingProject) => Array<string | null | undefined>,
): string[] {
  return [
    ...new Set(
      (projectIndex.value?.projects ?? [])
        .flatMap(selectValues)
        .filter((value): value is string => Boolean(value)),
    ),
  ].sort()
}

const domainOptions = computed(() =>
  availableValues((project) => [project.primary_domain]),
)
const userOptions = computed(() =>
  availableValues((project) => project.user_tags),
)
const jtbdOptions = computed(() =>
  availableValues((project) => [project.primary_jtbd]),
)
const formOptions = computed(() =>
  availableValues((project) => project.product_forms),
)
const aiRoleOptions = computed(() =>
  availableValues((project) => [project.ai_role]),
)

function clearFilters(): void {
  query.value = ''
  analysisFilter.value = 'all'
  domainFilter.value = ''
  userFilter.value = ''
  jtbdFilter.value = ''
  formFilter.value = ''
  aiRoleFilter.value = ''
}

const pageCount = computed(() => Math.max(1, Math.ceil(filteredProjects.value.length / pageSize)))
const visibleProjects = computed(() =>
  filteredProjects.value
    .slice((page.value - 1) * pageSize, page.value * pageSize)
    .map((project) => ({ project, summary: toProjectSummary(project) })),
)

function exportFilteredProjects(): void {
  const dataVersion = projectIndex.value?.meta.data_version ?? 'current'
  downloadCsv(
    `cid-insights-projects-${dataVersion}.csv`,
    projectExportColumns,
    filteredProjects.value.map((project) => ({
      project_id: project.project_id,
      project_name: project.project_name,
      developer_name: project.developer_name,
      primary_url: project.primary_url,
      status: project.status,
      analysis_status: project.analysis_status,
      collected_on: project.collected_on,
      primary_domain: project.primary_domain,
      primary_jtbd: project.primary_jtbd,
      target_users: project.user_tags.join(' | '),
      product_forms: project.product_forms.join(' | '),
      ai_role: project.ai_role,
      one_sentence: project.one_sentence,
    })),
  )
}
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
          :class="{ 'button--active': analysisFilter === 'stale' }"
          type="button"
          @click="analysisFilter = 'stale'"
        >
          待更新
        </button>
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
      <div class="filter-row" aria-label="组合筛选">
        <label>
          <span>领域</span>
          <select v-model="domainFilter">
            <option value="">全部</option>
            <option v-for="value in domainOptions" :key="value" :value="value">
              {{ labelDimensionValue('primary_domain', value) }}
            </option>
          </select>
        </label>
        <label>
          <span>用户</span>
          <select v-model="userFilter">
            <option value="">全部</option>
            <option v-for="value in userOptions" :key="value" :value="value">
              {{ labelDimensionValue('target_user', value) }}
            </option>
          </select>
        </label>
        <label>
          <span>用户任务</span>
          <select v-model="jtbdFilter">
            <option value="">全部</option>
            <option v-for="value in jtbdOptions" :key="value" :value="value">
              {{ labelDimensionValue('primary_jtbd', value) }}
            </option>
          </select>
        </label>
        <label>
          <span>产品形态</span>
          <select v-model="formFilter">
            <option value="">全部</option>
            <option v-for="value in formOptions" :key="value" :value="value">
              {{ labelDimensionValue('product_form', value) }}
            </option>
          </select>
        </label>
        <label>
          <span>AI 角色</span>
          <select v-model="aiRoleFilter">
            <option value="">全部</option>
            <option v-for="value in aiRoleOptions" :key="value" :value="value">
              {{ labelDimensionValue('ai_role', value) }}
            </option>
          </select>
        </label>
        <button class="button" type="button" @click="clearFilters">清除筛选</button>
      </div>

      <div class="explorer__summary">
        <span>找到 <strong>{{ filteredProjects.length.toLocaleString('zh-CN') }}</strong> 个项目</span>
        <span>第 {{ page }} / {{ pageCount }} 页</span>
        <button
          class="export-button"
          type="button"
          :disabled="!filteredProjects.length"
          @click="exportFilteredProjects"
        >
          导出筛选结果 CSV
        </button>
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

.filter-row {
  display: grid;
  grid-template-columns: repeat(5, minmax(120px, 1fr)) auto;
  gap: 10px;
  padding: 14px 18px;
  border-top: 1px solid var(--line);
  background: var(--surface-muted);
}

.filter-row label {
  display: grid;
  gap: 4px;
  color: var(--ink-faint);
  font-size: 10px;
}

.filter-row select {
  min-width: 0;
  min-height: 38px;
  padding: 0 30px 0 10px;
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-sm);
  color: var(--ink);
  background: var(--surface);
}

.filter-row .button {
  align-self: end;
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

.export-button {
  padding: 4px 0;
  color: var(--blue);
  background: transparent;
  cursor: pointer;
  font-size: 12px;
  font-weight: 700;
}

.export-button:disabled {
  color: var(--ink-faint);
  cursor: not-allowed;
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

@media (max-width: 980px) {
  .filter-row {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 560px) {
  .filter-row {
    grid-template-columns: 1fr;
  }

  .explorer__summary {
    flex-wrap: wrap;
  }

  .pagination {
    width: 100%;
    margin-left: 0;
  }
}
</style>
