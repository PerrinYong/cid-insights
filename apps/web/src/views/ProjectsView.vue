<script setup lang="ts">
import { projectJumps } from '@/seo/pages'
import { recordDownload } from '@/analytics'
import { computed, nextTick, onBeforeUnmount, onMounted, ref, shallowRef, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import DataLoadErrorNotice from '@/components/data/DataLoadErrorNotice.vue'
import DataLoadingNotice from '@/components/data/DataLoadingNotice.vue'
import DataScopeNotice from '@/components/data/DataScopeNotice.vue'
import StatusPill from '@/components/data/StatusPill.vue'
import ProjectTagGroups from '@/components/projects/ProjectTagGroups.vue'
import { downloadCsv } from '@/data/csv'
import {
  loadProjectCatalog,
  loadProjectPage,
  loadDirectoryCatalog,
  searchDirectory,
  exportDirectory,
  type ServingProject,
  toProjectSummary,
  type ProjectCatalogPayload,
  type ProjectPagePayload,
} from '@/data/serving'
import {
  filterProjects,
  matchingUsageContexts,
  searchableProjectText,
  sortProjects,
  type AnalysisFilter,
  type ProjectFilters,
  type ProjectSort,
} from '@/projects/project-explorer'
import { topicName } from '@/content/metric-labels'
import { mentionExcerpt } from '@/projects/mention'
import { choices, chosen, toggleChoice } from '@/projects/compare'
import { baseFilters, conflictingAxes, scopeParams } from '@/projects/groups'
import GroupPanel from '@/components/projects/GroupPanel.vue'
import { labelDimensionValue } from '@/taxonomy/labels'

const route = useRoute()
const router = useRouter()
const catalog = shallowRef<ProjectCatalogPayload>()
const currentPage = shallowRef<ProjectPagePayload>()
const advancedOpen = ref(false)
const fullPricing = shallowRef<string[]>()
const pricingError = ref(false)
const exporting = ref(false)
const exportError = ref(false)
async function expandFilters(event: Event) {
  advancedOpen.value = (event.currentTarget as HTMLDetailsElement).open
  if (!advancedOpen.value || fullPricing.value) return
  pricingError.value = false
  try {
    fullPricing.value = (await loadProjectCatalog()).facets.pricing_model ?? []
  } catch {
    pricingError.value = true
  }
}
const loadingProjects = ref(true)
const loadError = ref('')
const showFilters = ref(false)
const query = ref(typeof route.query.q === 'string' ? route.query.q : '')
const mention = ref(route.query.match === 'mention')
const scope = ref(scopeParams(route.query))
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
const statusFilter = ref(typeof route.query.status === 'string' ? route.query.status : '')
const sourceBoardFilter = ref(
  typeof route.query.source === 'string' ? route.query.source : '',
)
const deliveryModeFilter = ref(
  typeof route.query.delivery === 'string' ? route.query.delivery : '',
)
const capabilityFilter = ref(
  typeof route.query.capability === 'string' ? route.query.capability : '',
)
const technologyFilter = ref(
  typeof route.query.technology === 'string' ? route.query.technology : '',
)
const humanNeedFilter = ref(typeof route.query.need === 'string' ? route.query.need : '')
const technicalDomainFilter = ref(typeof route.query.technicalDomain === 'string' ? route.query.technicalDomain : '')
const pricingModelFilter = ref(typeof route.query.pricing === 'string' ? route.query.pricing : '')
const monetizationFilter = ref(typeof route.query.monetization === 'string' ? route.query.monetization : '')
const openSourceFilter = ref(typeof route.query.openSource === 'string' ? route.query.openSource : '')
const sort = ref<ProjectSort>(
  route.query.sort === 'collected_asc' ||
  route.query.sort === 'name_asc' ||
  route.query.sort === 'name_desc'
    ? route.query.sort
    : 'collected_desc',
)
const initialPage = Number(route.query.page)
const page = ref(Number.isSafeInteger(initialPage) && initialPage > 0 ? initialPage : 1)
const resultBar = ref<HTMLElement>()
const pageSize = computed(() => catalog.value?.page_size ?? 40)
const projectExportColumns = [
  { key: 'project_id', label: '项目 ID' },
  { key: 'project_name', label: '项目名称' },
  { key: 'developer_name', label: '开发者' },
  { key: 'primary_url', label: '项目地址' },
  { key: 'status', label: topicName('status') },
  { key: 'analysis_status', label: '分析状态' },
  { key: 'collected_on', label: '收录日期' },
  { key: 'primary_domain', label: topicName('primary_domain') },
  { key: 'primary_jtbd', label: topicName('primary_jtbd') },
  { key: 'target_users', label: topicName('target_user') },
  { key: 'usage_contexts', label: '使用场景' },
  { key: 'product_forms', label: topicName('product_form') },
  { key: 'ai_role', label: topicName('ai_role') },
  { key: 'human_needs', label: topicName('human_need') },
  { key: 'capabilities', label: topicName('capability') },
  { key: 'delivery_modes', label: topicName('delivery_mode') },
  { key: 'monetization_status', label: topicName('monetization_status') },
  { key: 'pricing_models', label: topicName('pricing_model') },
  { key: 'technical_domains', label: topicName('technical_domain') },
  { key: 'technical_layers', label: topicName('technical_layer') },
  { key: 'technologies', label: topicName('technology') },
  { key: 'open_source', label: topicName('open_source') },
  { key: 'one_sentence', label: '一句话说明' },
]

onMounted(refreshProjectData)

watch(
  [
    query,
    mention,
    analysisFilter,
    domainFilter,
    userFilter,
    jtbdFilter,
    formFilter,
    aiRoleFilter,
    statusFilter,
    sourceBoardFilter,
    deliveryModeFilter,
    capabilityFilter,
    technologyFilter,
    humanNeedFilter,
    technicalDomainFilter,
    pricingModelFilter,
    monetizationFilter,
    openSourceFilter,
    sort,
  ],
  ([nextQuery], [previousQuery]) => {
    if (restoringFilters) return
    page.value = 1
    if (conflictingAxes({ ...scope.value, domain: domainFilter.value, jtbd: jtbdFilter.value,
      user: userFilter.value, form: formFilter.value, delivery: deliveryModeFilter.value })) {
      scope.value = { ...scope.value, left: undefined, right: undefined, group: undefined }
    }
    if (scope.value.window && analysisFilter.value !== 'approved') scope.value = { ...scope.value, window: undefined }
    void router.replace({
      query: {
        ...scope.value,
        ...(query.value ? { q: query.value } : {}),
        ...(mention.value ? { match: 'mention' } : {}),
        ...(analysisFilter.value !== 'all' ? { analysis: analysisFilter.value } : {}),
        ...(domainFilter.value ? { domain: domainFilter.value } : {}),
        ...(userFilter.value ? { user: userFilter.value } : {}),
        ...(jtbdFilter.value ? { jtbd: jtbdFilter.value } : {}),
        ...(formFilter.value ? { form: formFilter.value } : {}),
        ...(aiRoleFilter.value ? { ai: aiRoleFilter.value } : {}),
        ...(statusFilter.value ? { status: statusFilter.value } : {}),
        ...(sourceBoardFilter.value ? { source: sourceBoardFilter.value } : {}),
        ...(deliveryModeFilter.value ? { delivery: deliveryModeFilter.value } : {}),
        ...(capabilityFilter.value ? { capability: capabilityFilter.value } : {}),
        ...(technologyFilter.value ? { technology: technologyFilter.value } : {}),
        ...(humanNeedFilter.value ? { need: humanNeedFilter.value } : {}),
        ...(technicalDomainFilter.value ? { technicalDomain: technicalDomainFilter.value } : {}),
        ...(pricingModelFilter.value ? { pricing: pricingModelFilter.value } : {}),
        ...(monetizationFilter.value ? { monetization: monetizationFilter.value } : {}),
        ...(openSourceFilter.value ? { openSource: openSourceFilter.value } : {}),
        ...(sort.value !== 'collected_desc' ? { sort: sort.value } : {}),
      },
    })
    scheduleRefresh(nextQuery !== previousQuery && !!query.value.trim())
  },
)

function pageLocation(next: number) {
  return { query: { ...route.query, page: next > 1 ? String(next) : undefined } }
}

function followPage(event: MouseEvent, next: number) {
  if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey || event.button !== 0) return
  event.preventDefault()
  changePage(next)
}

function changePage(next: number) {
  if (loadingProjects.value || next < 1 || next > pageCount.value) return
  page.value = next
  void router.push(pageLocation(next))
  void refreshProjectData()
  resultBar.value?.scrollIntoView({ block: 'start' })
}

const hasActiveQuery = computed(() => Boolean(
  query.value.trim() || mention.value || Object.values(scope.value).some(Boolean) || analysisFilter.value !== 'all' || activeFilters.value.length || sort.value !== 'collected_desc',
))

// A history entry can restore a different filter set as well as a different page.
let restoringFilters = false
watch(() => route.query, params => {
  if (route.name !== 'projects' || !catalog.value) return
  const fields = {
    q: query, domain: domainFilter, user: userFilter, jtbd: jtbdFilter, form: formFilter,
    ai: aiRoleFilter, status: statusFilter, source: sourceBoardFilter, delivery: deliveryModeFilter,
    capability: capabilityFilter, technology: technologyFilter, need: humanNeedFilter,
    technicalDomain: technicalDomainFilter, pricing: pricingModelFilter,
    monetization: monetizationFilter, openSource: openSourceFilter,
  }
  const previous = filters.value
  const incoming = scopeParams(params)
  if (JSON.stringify(incoming) !== JSON.stringify(scope.value)) scope.value = incoming
  const order = sort.value
  for (const [key, field] of Object.entries(fields)) field.value = typeof params[key] === 'string' ? params[key] : ''
  mention.value = params.match === 'mention'
  analysisFilter.value = params.analysis === 'approved' || params.analysis === 'stale' ||
    params.analysis === 'not_analyzed' ? params.analysis : 'all'
  sort.value = params.sort === 'name_asc' || params.sort === 'name_desc' ||
    params.sort === 'collected_asc' ? params.sort : 'collected_desc'
  const next = Number(params.page ?? 1)
  if (previous !== filters.value || order !== sort.value) {
    restoringFilters = true
    void nextTick(() => { restoringFilters = false })
  } else if (!Number.isSafeInteger(next) || next < 1 || next > pageCount.value || next === page.value) return
  page.value = Number.isSafeInteger(next) && next > 0 ? next : 1
  void refreshProjectData()
})

let pending: AbortController | undefined
let timer: ReturnType<typeof setTimeout> | undefined
function cancelRefresh() {
  clearTimeout(timer)
  pending?.abort()
}
onBeforeUnmount(cancelRefresh)

function scheduleRefresh(delay: boolean) {
  cancelRefresh()
  loadingProjects.value = true
  if (delay) timer = setTimeout(refreshProjectData, 180)
  else void refreshProjectData()
}

const localSearch = new WeakMap<ServingProject, string>()
function searchText(item: ServingProject) {
  let text = localSearch.get(item)
  if (text === undefined) {
    text = searchableProjectText(item)
    localSearch.set(item, text)
  }
  return text
}

async function refreshProjectData(): Promise<void> {
  cancelRefresh()
  pending = new AbortController()
  const { signal } = pending
  loadError.value = ''
  loadingProjects.value = true
  try {
    const selection = filters.value
    const order = sort.value
    const n = page.value
    const catalogRequest = loadDirectoryCatalog()
    const [index, result] = await Promise.all([
      catalogRequest,
      hasActiveQuery.value
        ? searchDirectory(selection, order, n, 'zh', signal,
          rows => sortProjects(filterProjects(rows, baseFilters(selection), searchText), order))
        : n === 1 ? loadProjectPage(1) : catalogRequest.then(c => loadProjectPage(n > c.page_count ? 1 : n)),
    ])
    if (signal.aborted) return
    catalog.value = index
    if (n > 1 && (n - 1) * index.page_size >= result.total) {
      page.value = 1
      void router.replace(pageLocation(1))
      return refreshProjectData()
    }
    currentPage.value = result
  } catch (error) {
    if (signal.aborted) return
    loadError.value = error instanceof Error ? error.message : '无法读取项目列表。'
  } finally {
    if (!signal.aborted) loadingProjects.value = false
  }
}

const filters = computed<ProjectFilters>(() => ({
  ...scope.value,
  search: query.value,
  match: mention.value ? 'mention' : undefined,
  analysis: analysisFilter.value,
  domain: domainFilter.value,
  user: userFilter.value,
  jtbd: jtbdFilter.value,
  productForm: formFilter.value,
  aiRole: aiRoleFilter.value,
  status: statusFilter.value,
  sourceBoard: sourceBoardFilter.value,
  deliveryMode: deliveryModeFilter.value,
  capability: capabilityFilter.value,
  technology: technologyFilter.value,
  humanNeed: humanNeedFilter.value,
  technicalDomain: technicalDomainFilter.value,
  pricingModel: pricingModelFilter.value,
  monetizationStatus: monetizationFilter.value,
  openSource: openSourceFilter.value,
}))
const facet = (name: string): string[] => catalog.value?.facets[name] ?? []
const domainOptions = computed(() => facet('primary_domain'))
const userOptions = computed(() => facet('user'))
const jtbdOptions = computed(() => facet('primary_jtbd'))
const formOptions = computed(() => facet('product_form'))
const aiRoleOptions = computed(() => facet('ai_role'))
const statusOptions = computed(() => facet('status'))
const sourceBoardOptions = computed(() => facet('source_board'))
const deliveryModeOptions = computed(() => facet('delivery_mode'))
const capabilityOptions = computed(() => facet('capability'))
const technologyOptions = computed(() => facet('technology'))
const humanNeedOptions = computed(() => facet('human_need'))
const technicalDomainOptions = computed(() => facet('technical_domain'))
const pricingModelOptions = computed(() => {
  const values = fullPricing.value ?? facet('pricing_model')
  const active = pricingModelFilter.value
  return active && !values.includes(active) ? [active, ...values] : values
})
const monetizationOptions = computed(() => facet('monetization_status'))
const openSourceOptions = computed(() => facet('open_source'))
const primaryFilters = [
  ['primary_domain', domainFilter], ['target_user', userFilter], ['primary_jtbd', jtbdFilter],
  ['product_form', formFilter], ['ai_role', aiRoleFilter],
] as const
const advancedFilters = [
  ['status', statusFilter], ['source_board', sourceBoardFilter], ['delivery_mode', deliveryModeFilter],
  ['capability', capabilityFilter], ['technology', technologyFilter], ['human_need', humanNeedFilter],
  ['technical_domain', technicalDomainFilter], ['pricing_model', pricingModelFilter],
  ['monetization_status', monetizationFilter], ['open_source', openSourceFilter],
] as const
const activeAdvancedFilterCount = computed(() => advancedFilters.filter(([, field]) => field.value).length)
const activeFilters = computed(() => [...primaryFilters, ...advancedFilters].flatMap(([key, field]) =>
  field.value ? [{
    key, label: topicName(key) + ' · ' + labelDimensionValue(key, field.value),
    remove: () => { field.value = '' },
  }] : [],
))

function clearFilters(): void {
  if (Object.values(scope.value).some(Boolean)) {
    void router.push('/projects')
    return
  }
  query.value = ''
  mention.value = false
  analysisFilter.value = 'all'
  for (const filter of activeFilters.value) filter.remove()
  sort.value = 'collected_desc'
}

const totalResults = computed(() => currentPage.value?.total ?? 0)
const pageCount = computed(() => Math.max(1, Math.ceil(totalResults.value / pageSize.value)))
const visibleProjects = computed(() =>
  (currentPage.value?.projects ?? []).map((project) => ({
      project,
      summary: toProjectSummary(project),
      matchedUsageContexts: mention.value ? [] : matchingUsageContexts(project, query.value),
      excerpt: mention.value ? mentionExcerpt(project, query.value) : undefined,
    })),
)

async function exportFilteredProjects(): Promise<void> {
  recordDownload()
  exporting.value = true
  exportError.value = false
  const selection = filters.value
  const order = sort.value
  try {
    const projects = await exportDirectory(selection, order, 'zh',
      rows => sortProjects(filterProjects(rows, baseFilters(selection), searchText), order))
    saveCsv(projects)
  } catch {
    exportError.value = true
  } finally {
    exporting.value = false
  }
}

function saveCsv(projects: ServingProject[]) {
  const dataVersion = catalog.value?.meta.data_version ?? 'current'
  downloadCsv(
    `cid-insights-projects-${dataVersion}.csv`,
    projectExportColumns,
    projects.map((project) => ({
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
      usage_contexts: project.usage_contexts.join(' | '),
      product_forms: project.product_forms.join(' | '),
      ai_role: project.ai_role,
      human_needs: (project.human_need_tags ?? []).join(' | '),
      capabilities: project.capability_tags.join(' | '),
      delivery_modes: project.delivery_modes.join(' | '),
      monetization_status: project.monetization_status,
      pricing_models: (project.pricing_models ?? []).join(' | '),
      technical_domains: (project.technical_domain_tags ?? []).join(' | '),
      technical_layers: (project.technical_layer_tags ?? []).join(' | '),
      technologies: project.technology_tags.join(' | '),
      open_source: project.open_source,
      one_sentence: project.one_sentence,
    })),
  )
}
</script>

<template>
  <div class="page library" :aria-busy="loadingProjects">
    <header class="page-header">
      <div>
        <h1 class="page-title">项目库</h1>
        <p class="page-lede">
          在中国独立开发者项目列表中按需求、平台和产品类型筛选，点开项目名查看具体做法、局限和原始链接。
        </p>
      </div>
    </header>

    <DataLoadErrorNotice
      v-if="loadError"
      :message="loadError"
      @retry="refreshProjectData"
    />
    <DataLoadingNotice v-else-if="!catalog" message="项目目录正在准备" />
    <DataScopeNotice v-else :meta="catalog.meta" />

    <section class="explorer panel">
      <div class="explorer__toolbar">
        <label class="search">
          <svg aria-hidden="true" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><circle cx="10" cy="10" r="7" /><path d="m15 15 6 6" /></svg>
          <span class="sr-only">搜索项目</span>
          <input
            v-model="query"
            type="search"
            aria-label="搜索项目"
            :placeholder="mention ? '查找明确提及的词' : '搜项目、需求、开发者或技术'"
          />
        </label>
        <select v-model="mention" class="search-scope" aria-label="搜索范围">
          <option :value="false">全部内容</option>
          <option :value="true">仅项目名和中文一句话简介</option>
        </select>
        <label class="analysis-filter">分析进度
          <select v-model="analysisFilter">
            <option value="all">全部项目</option>
            <option value="approved">已分析</option>
            <option value="not_analyzed">待分析</option>
            <option value="stale">待更新</option>
          </select>
        </label>
      </div>
      <p v-if="mention" class="mention-note">查找明确提到这个词的项目。是否支持该功能，请查看项目资料。</p>
      <button class="filter-toggle" type="button" aria-controls="project-filters" :aria-expanded="showFilters" @click="showFilters = !showFilters">
        {{ showFilters ? '收起筛选' : '按领域、用户或功能筛选' }}
        <span aria-hidden="true">{{ showFilters ? '−' : '+' }}</span>
      </button>
      <div id="project-filters" :class="{ 'filters-closed': !showFilters }">
        <div class="filter-row" aria-label="组合筛选">
          <label>
            <span>{{ topicName('primary_domain') }}</span>
            <select v-model="domainFilter">
              <option value="">全部</option>
              <option v-for="value in domainOptions" :key="value" :value="value">
                {{ labelDimensionValue('primary_domain', value) }}
              </option>
            </select>
          </label>
          <label>
            <span>{{ topicName('target_user') }}</span>
            <select v-model="userFilter">
              <option value="">全部</option>
              <option v-for="value in userOptions" :key="value" :value="value">
                {{ labelDimensionValue('target_user', value) }}
              </option>
            </select>
          </label>
          <label>
            <span>{{ topicName('primary_jtbd') }}</span>
            <select v-model="jtbdFilter">
              <option value="">全部</option>
              <option v-for="value in jtbdOptions" :key="value" :value="value">
                {{ labelDimensionValue('primary_jtbd', value) }}
              </option>
            </select>
          </label>
          <label>
            <span>{{ topicName('product_form') }}</span>
            <select v-model="formFilter">
              <option value="">全部</option>
              <option v-for="value in formOptions" :key="value" :value="value">
                {{ labelDimensionValue('product_form', value) }}
              </option>
            </select>
          </label>
          <label>
            <span>{{ topicName('ai_role') }}</span>
            <select v-model="aiRoleFilter">
              <option value="">全部</option>
              <option v-for="value in aiRoleOptions" :key="value" :value="value">
                {{ labelDimensionValue('ai_role', value) }}
              </option>
            </select>
          </label>
          <button class="button" type="button" @click="clearFilters">清除筛选</button>
        </div>
        <details class="advanced-filters" @toggle="expandFilters" :open="activeAdvancedFilterCount > 0">
          <summary>
            <span>更多筛选</span>
            <strong v-if="activeAdvancedFilterCount">
              已选 {{ activeAdvancedFilterCount }} 项高级筛选
            </strong>
            <small v-else>来源、状态、运行方式、功能与技术</small>
          </summary>
          <div v-if="advancedOpen || activeAdvancedFilterCount" class="advanced-filters__grid" aria-label="高级组合筛选">
            <label>
              <span>{{ topicName('status') }}</span>
              <select v-model="statusFilter">
                <option value="">全部</option>
                <option v-for="value in statusOptions" :key="value" :value="value">
                  {{ labelDimensionValue('status', value) }}
                </option>
              </select>
            </label>
            <label>
              <span>{{ topicName('source_board') }}</span>
              <select v-model="sourceBoardFilter">
                <option value="">全部</option>
                <option v-for="value in sourceBoardOptions" :key="value" :value="value">
                  {{ labelDimensionValue('source_board', value) }}
                </option>
              </select>
            </label>
            <label>
              <span>{{ topicName('delivery_mode') }}</span>
              <select v-model="deliveryModeFilter">
                <option value="">全部</option>
                <option v-for="value in deliveryModeOptions" :key="value" :value="value">
                  {{ labelDimensionValue('delivery_mode', value) }}
                </option>
              </select>
            </label>
            <label>
              <span>{{ topicName('capability') }}</span>
              <select v-model="capabilityFilter">
                <option value="">全部</option>
                <option v-for="value in capabilityOptions" :key="value" :value="value">
                  {{ labelDimensionValue('capability', value) }}
                </option>
              </select>
            </label>
            <label>
              <span>{{ topicName('technology') }}</span>
              <select v-model="technologyFilter">
                <option value="">全部</option>
                <option v-for="value in technologyOptions" :key="value" :value="value">
                  {{ labelDimensionValue('technology', value) }}
                </option>
              </select>
            </label>
            <label>
              <span>{{ topicName('human_need') }}</span>
              <select v-model="humanNeedFilter"><option value="">全部</option><option v-for="value in humanNeedOptions" :key="value" :value="value">{{ labelDimensionValue('human_need', value) }}</option></select>
            </label>
            <label>
              <span>{{ topicName('technical_domain') }}</span>
              <select v-model="technicalDomainFilter"><option value="">全部</option><option v-for="value in technicalDomainOptions" :key="value" :value="value">{{ labelDimensionValue('technical_domain', value) }}</option></select>
            </label>
            <label>
              <span>{{ topicName('monetization_status') }}</span>
              <select v-model="monetizationFilter"><option value="">全部</option><option v-for="value in monetizationOptions" :key="value" :value="value">{{ labelDimensionValue('monetization_status', value) }}</option></select>
            </label>
            <label>
              <span>{{ topicName('pricing_model') }}</span>
              <small v-if="pricingError" role="alert">详细定价加载失败，请收起后重试。</small>
              <select v-model="pricingModelFilter"><option value="">全部</option><option v-for="value in pricingModelOptions" :key="value" :value="value">{{ labelDimensionValue('pricing_model', value) }}</option></select>
            </label>
            <label>
              <span>{{ topicName('open_source') }}</span>
              <select v-model="openSourceFilter"><option value="">全部</option><option v-for="value in openSourceOptions" :key="value" :value="value">{{ labelDimensionValue('open_source', value) }}</option></select>
            </label>
          </div>
        </details>
      </div>

      <div v-if="activeFilters.length" class="active-filters">
        <span>已启用 {{ activeFilters.length }} 项</span>
        <button v-for="item in activeFilters" :key="item.key" type="button"
          @click="item.remove">
          <span class="sr-only">取消筛选 </span>{{ item.label }} <span aria-hidden="true">×</span>
        </button>
      </div>
      <GroupPanel v-if="catalog" :facets="catalog.facets" :groups="loadingProjects || loadError ? undefined : currentPage?.groups" />
      <div class="explorer__summary" ref="resultBar">
        <span role="status" aria-live="polite" v-if="!loadingProjects && !loadError">找到 <strong>{{ totalResults.toLocaleString('zh-CN') }}</strong> 个项目</span>
        <span v-if="!loadingProjects && totalResults">第 {{ page }} / {{ pageCount }} 页</span>
        <label class="sort-control">
          <span>排序</span>
          <select v-model="sort">
            <option value="collected_desc">最近收录</option>
            <option value="collected_asc">最早收录</option>
            <option value="name_asc">名称 A–Z</option>
            <option value="name_desc">名称 Z–A</option>
          </select>
        </label>
        <button
          class="export-button"
          type="button"
          :disabled="exporting || !totalResults || loadingProjects || Boolean(loadError)"
          @click="exportFilteredProjects"
        >
          {{ exporting ? '正在准备 CSV…' : '导出筛选结果 CSV' }}
        </button>
        <span v-if="exportError" role="alert">导出失败，请重试。</span>
        <div class="pagination">
          <button type="button" :disabled="loadingProjects || page <= 1" @click="changePage(page - 1)">上一页</button>
          <button type="button" :disabled="loadingProjects || page >= pageCount" @click="changePage(page + 1)">下一页</button>
        </div>
      </div>

      <DataLoadingNotice v-if="catalog && loadingProjects" message="正在读取匹配的项目…" />
      <div v-else-if="catalog && !loadError && !totalResults" class="no-results" role="status">
        <strong>没有找到匹配的项目</strong>
        <button v-if="mention" type="button" class="button" @click="mention = false">改搜全部内容</button>
        <p>试试更短的关键词，或减少筛选条件。</p>
        <button v-if="query" type="button" class="button" @click="query = ''">移除关键词</button>
        <button type="button" class="button" @click="clearFilters">查看全部项目</button>
      </div>
      <div v-else-if="catalog && !loadError" class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>项目与用途</th>
              <th>领域</th>
              <th>产品形态</th>
              <th>{{ topicName('ai_role') }}</th>
              <th>状态</th>
              <th>分析状态</th>
              <th>收录时间</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="{ project, summary, matchedUsageContexts, excerpt } in visibleProjects"
              :key="project.project_id"
            >
              <td>
                <RouterLink :to="`/projects/${project.project_id}`">
                  <strong>{{ project.project_name }}<svg aria-hidden="true" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M3 12h17m-7-7 7 7-7 7" /></svg></strong>
                  <small v-if="excerpt" class="mention-hit">{{ excerpt.name ? '名称提及' : '简介提及' }} · {{ excerpt.before }}<mark>{{ excerpt.hit }}</mark>{{ excerpt.after }}</small>
                  <span v-if="!excerpt || excerpt.name">{{ project.one_sentence || '上游未提供项目说明。' }}</span>
                  <small v-if="matchedUsageContexts.length" class="usage-context">
                    场景：{{ matchedUsageContexts.join(' · ') }}
                  </small>
                </RouterLink>
                <ProjectTagGroups :project="project" compact />
                <button class="compare-add" :aria-pressed="chosen(project.project_id)" :disabled="choices.length === 3 && !chosen(project.project_id)"
                  @click="toggleChoice(project.project_id, project.project_name)">{{ chosen(project.project_id) ? '移出对比' : '加入对比' }}</button>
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
        <nav v-if="pageCount > 1" class="pagination bottom-pages" aria-label="项目翻页">
          <a v-if="!hasActiveQuery && page > 2" :href="router.resolve(pageLocation(1)).href"
            @click="followPage($event, 1)">首页</a>
          <a v-if="!loadingProjects && page > 1" :href="router.resolve(pageLocation(page - 1)).href" rel="prev"
            @click="followPage($event, page - 1)">← 上一页</a>
          <button v-else disabled>← 上一页</button>
          <span>第 {{ page }} / {{ pageCount }} 页</span>
          <a v-if="!loadingProjects && page < pageCount" :href="router.resolve(pageLocation(page + 1)).href" rel="next"
            @click="followPage($event, page + 1)">下一页 →</a>
          <button v-else disabled>下一页 →</button>
          <a v-if="!hasActiveQuery && page + 1 < pageCount" :href="router.resolve(pageLocation(pageCount)).href"
            @click="followPage($event, pageCount)">末页</a>
          <details v-if="!hasActiveQuery && page === 1 && pageCount > 10" class="jump-pages">
            <summary>按页跳转</summary>
            <a v-for="n in projectJumps(page, pageCount)" :key="n" :href="router.resolve(pageLocation(n)).href"
               @click="followPage($event, n)">第 {{ n }} 页</a>
          </details>
        </nav>
      </div>
    </section>
  </div>
</template>

<style scoped>
.library { gap: 18px; }
.library :deep(.data-scope) { display: flex; flex-wrap: wrap; align-items: baseline; padding: 0; border: none; background: transparent; }
.library :deep(.data-scope__details) { margin-left: 0; }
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
  font-size: 12px;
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

.advanced-filters {
  border-top: 1px solid var(--line);
  background: var(--surface);
}

.advanced-filters summary {
  display: flex;
  min-height: 46px;
  gap: 10px;
  align-items: center;
  padding: 10px 18px;
  color: var(--ink-soft);
  cursor: pointer;
  font-size: 12px;
}

.advanced-filters summary::marker {
  color: var(--blue);
}

.advanced-filters summary strong {
  color: var(--blue);
  font-size: 11px;
}

.advanced-filters summary small {
  color: var(--ink-faint);
}

.advanced-filters__grid {
  display: grid;
  grid-template-columns: repeat(5, minmax(120px, 1fr));
  gap: 10px;
  padding: 0 18px 16px;
}

.advanced-filters__grid label {
  display: grid;
  gap: 4px;
  color: var(--ink-faint);
  font-size: 12px;
}

.advanced-filters__grid select,
.sort-control select {
  min-width: 0;
  min-height: 38px;
  padding: 0 30px 0 10px;
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-sm);
  color: var(--ink);
  background: var(--surface);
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
  flex: 1 1 min(380px, 100%);
  min-width: 0;
  min-height: 40px;
  gap: 8px;
  align-items: center;
  padding: 0 13px;
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-sm);
  background: var(--surface-strong);
}

.search input::placeholder { color: var(--ink-faint); }
.search:focus-within { border-color: var(--focus); }
.search input {
  width: 100%;
  border: 0;
  outline: 0;
  background: transparent;
}

.analysis-filter, .active-filters { display: flex; gap: 8px; align-items: center; color: var(--ink-soft); font-size: 14px; }
.analysis-filter select { min-height: 40px; padding-inline: 10px; border: 1px solid var(--line-strong); border-radius: var(--radius-sm); background: var(--surface); }
.active-filters { flex-wrap: wrap; padding: 10px 16px; border-top: 1px solid var(--line); }
.active-filters button { padding: 6px 12px; background: var(--blue-soft); color: var(--blue); border-radius: var(--radius-sm); cursor: pointer; }
.active-filters button:hover { box-shadow: inset 0 0 0 1px var(--blue); }
.no-results button { margin: 10px 4px 0; }
.search input { min-width: 0; }
.compare-add { color: var(--blue); font-weight: 650; font-size: 13px; background: transparent; padding: 8px 0; cursor: pointer; }
.compare-add:disabled { opacity: .55; cursor: default; }
.search-scope { max-width: 100%; min-height: 42px; padding: 6px 10px; color: var(--ink); background: var(--surface); border: 1px solid var(--line-strong); border-radius: var(--radius-sm); }
.mention-note { color: var(--ink-soft); margin: 10px 16px; font-size: 14px; }
.mention-hit { color: var(--ink-soft); font-size: 14px; line-height: 1.65; overflow-wrap: anywhere; }
.mention-hit mark { background: var(--gold-soft); color: var(--ink); font-weight: 750; text-decoration: underline; }
.explorer__summary {
  scroll-margin-top: 68px;
  display: flex;
  gap: 18px;
  align-items: center;
  padding: 10px 18px;
  color: var(--ink-faint);
  background: var(--surface-muted);
  font-size: 12px;
}

.sort-control {
  display: flex;
  gap: 8px;
  align-items: center;
  color: var(--ink-faint);
}

.sort-control select {
  min-height: 32px;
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

.jump-pages { flex-basis: 100%; text-align: center; }
.jump-pages summary { cursor: pointer; color: var(--blue); padding: 8px; }
.jump-pages a { padding-inline: 10px; }
.bottom-pages { flex-wrap: wrap; padding: 14px 0; justify-content: center; align-items: center; font-size: 14px; }
.pagination a { display: inline-flex; align-items: center; }
.pagination a, .pagination button {
  min-height: 40px;
  cursor: pointer;
  color: var(--blue);
  background: transparent;
}

.pagination button:disabled {
  cursor: not-allowed;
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
  font-size: 14px;
}

td:first-child {
  width: 38%;
}

td:first-child strong,
td:first-child span,
td:first-child small {
  display: block;
}

td:first-child strong svg { vertical-align: middle; margin-left: 6px; }
td:first-child strong {
  margin-bottom: 5px;
  color: var(--blue);
  font-size: 17px;
}

td:first-child span {
  display: -webkit-box;
  overflow: hidden;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
}

.usage-context {
  margin-top: 7px;
  color: var(--ink-faint);
  font-size: 11px;
  line-height: 1.5;
}

tbody tr:hover, tbody tr:focus-within {
  background: var(--surface-muted);
}

.mono {
  font-family: var(--font-mono);
  font-size: 11px;
}

.filter-toggle { display: none; }
.no-results { padding: 40px 18px; text-align: center; }
.no-results p { margin: 6px 0; color: var(--ink-soft); }
@media (max-width: 980px) {
  .explorer__summary { flex-wrap: wrap; gap: 10px 16px; }
  .search { flex-basis: 100%; }
  .analysis-filter { width: 100%; justify-content: space-between; }
  table, tbody { display: block; min-width: 0; }
  thead { position: absolute; clip-path: inset(50%); width: 1px; height: 1px; overflow: hidden; }
  tr { display: flex; flex-wrap: wrap; gap: 6px 14px; padding: 22px 16px; border-bottom: 1px solid var(--line); }
  td { padding: 0; border: 0; font-size: 13px; }
  td:first-child { width: 100%; }
  td:first-child span { display: block; font-size: 16px; margin-bottom: 12px; }
  td:first-child strong { font-size: 19px; }
  td:last-child { align-self: center; }
  td:nth-child(4)::before { content: 'AI 的作用 · '; color: var(--ink-faint); }
  td:last-child::before { content: '收录于 '; }
  .pagination button { min-height: 42px; }
  .explorer__toolbar { gap: 5px; padding: 12px; }
  .filter-row { padding: 12px; }
  .filter-row label, .filter-row select { min-width: 0; width: 100%; }
  .filter-row select { padding-inline: 5px; }
  .filter-row,
  .advanced-filters__grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 560px) {
  .filter-row {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .filter-row .button { align-self: end; min-height: 38px; }
  .active-filters button { min-height: 42px; }
  .advanced-filters summary small, .filters-closed { display: none; }
  .filter-toggle { display: flex; width: 100%; min-height: 44px; padding: 10px 14px; justify-content: space-between; color: var(--blue); background: var(--surface); font-size: 14px; cursor: pointer; }
  .explorer__summary { align-items: center; padding: 12px; gap: 8px 12px; }
  .sort-control { order: 1; }
  .export-button { order: 2; }
  .pagination { gap: 2px; margin-left: auto; }
  .bottom-pages { gap: 4px 12px; }
  .bottom-pages > span { order: -1; flex-basis: 100%; text-align: center; color: var(--ink-soft); }
  .pagination button { padding-inline: 2px; }

  .advanced-filters__grid {
    grid-template-columns: 1fr;
  }

}
</style>
