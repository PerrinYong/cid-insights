<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'

import DataLoadErrorNotice from '@/components/data/DataLoadErrorNotice.vue'
import DataLoadingNotice from '@/components/data/DataLoadingNotice.vue'
import Breadcrumbs from '@/components/layout/Breadcrumbs.vue'
import SectionNav from '@/components/layout/SectionNav.vue'
import ResearchDetails from '@/components/presentation/ResearchDetails.vue'
import {
  loadProjectReferences,
  loadResearchCatalog,
  loadResearchPage,
  type ResearchCatalogPayload,
  type ResearchResultPage,
} from '@/data/serving'

const route = useRoute()
const catalog = ref<ResearchCatalogPayload>()
const resultPage = ref<ResearchResultPage>()
const projectNames = ref(new Map<string, string>())
const page = ref(1)
const loadError = ref('')

const collectionMeta: Record<string, { label: string; summary: string }> = {
  'metric-definitions': { label: '指标定义', summary: '每个指标计算什么、分母是什么，以及不能代表什么。' },
  'period-populations': { label: '周期总体', summary: '每个完整周/月包含多少项目、开发者和分析覆盖。' },
  observations: { label: '指标观测', summary: '指标在具体周期中的计数、分母、占比与不确定性。' },
  series: { label: '时间序列', summary: '把同一指标的周期观测组织成可复算序列。' },
  'rolling-windows': { label: '滚动窗口', summary: '跨多个完整周期形成的平滑观察窗口。' },
  comparisons: { label: '周期比较', summary: '近期与基线的计数、占比变化、精度和多重比较结果。' },
  trends: { label: '趋势模型', summary: '方向、证据等级、敏感性冲突和混杂提醒。' },
}

const collection = computed(() => String(route.params.collection))
const meta = computed(() => collectionMeta[collection.value])
const catalogItem = computed(() =>
  catalog.value?.collections.find((item) => item.collection === collection.value),
)
const browserPagesAvailable = computed(() => catalogItem.value?.publication === 'browser_pages')

async function loadPageData(): Promise<void> {
  loadError.value = ''
  resultPage.value = undefined
  try {
    const [catalogPayload, references] = await Promise.all([
      loadResearchCatalog(),
      loadProjectReferences(),
    ])
    catalog.value = catalogPayload
    projectNames.value = new Map(
      references.projects.map((project) => [project.project_id, project.project_name]),
    )
    const selectedCollection = catalogPayload.collections.find(
      (item) => item.collection === collection.value,
    )
    if (!selectedCollection) {
      throw new Error('未找到这个研究目录。')
    }
    if (selectedCollection.publication === 'browser_pages') {
      resultPage.value = await loadResearchPage(collection.value, page.value)
    }
  } catch (error) {
    loadError.value = error instanceof Error ? error.message : '无法读取研究目录。'
  }
}

watch(collection, () => { page.value = 1; void loadPageData() }, { immediate: true })
watch(page, () => { void loadPageData() })

function recordTitle(item: Record<string, unknown>): string {
  if (typeof item.public_name === 'string') return item.public_name
  const metric = typeof item.metric_id === 'string' ? item.metric_id : undefined
  const period = item.period && typeof item.period === 'object' && 'period_id' in item.period
    ? String((item.period as Record<string, unknown>).period_id)
    : typeof item.end_period_id === 'string' ? item.end_period_id : undefined
  return [metric, period].filter(Boolean).join(' · ') ||
    String(item.comparison_id ?? item.trend_id ?? item.series_id ?? item.rolling_window_id ?? '研究对象')
}

function recordSummary(item: Record<string, unknown>): string {
  if (typeof item.public_description === 'string') return item.public_description
  if (typeof item.share_change_pp === 'number') return `近期相对基线变化 ${item.share_change_pp >= 0 ? '+' : ''}${item.share_change_pp.toFixed(1)} 个百分点。`
  if (typeof item.direction === 'string') return `趋势方向：${item.direction}；证据等级：${String(item.evidence_grade ?? '未分级')}。`
  if (typeof item.count === 'number' && typeof item.denominator === 'number') return `计数 ${item.count} / 分母 ${item.denominator}。`
  return '展开查看完整字段、样本、口径和引用。'
}

const fieldLabels: Record<string, string> = {
  metric_id: '指标', period: '周期', value: '指标值', count: '计数', denominator: '分母',
  unknown_count: '未知数', coverage: '分析覆盖率', uncertainty: '不确定性', project_ids: '项目下钻',
  limitations: '限制', direction: '方向', evidence_grade: '证据等级', q_value: 'q 值',
  comparable: '可比较', precision_met: '达到精度门槛', material_effect: '达到实际幅度门槛',
  interpretation_boundary: '解释边界', numerator_definition: '分子定义', denominator_definition: '分母定义',
}

function fieldLabel(key: string): string { return fieldLabels[key] ?? key.replaceAll('_', ' ') }
function projectIds(item: Record<string, unknown>): string[] { return Array.isArray(item.project_ids) ? item.project_ids.map(String) : [] }
function otherEntries(item: Record<string, unknown>) { return Object.entries(item).filter(([key]) => key !== 'project_ids') }
function formatted(value: unknown): string {
  if (typeof value === 'number') return new Intl.NumberFormat('zh-CN', { maximumFractionDigits: 6 }).format(value)
  if (typeof value === 'boolean') return value ? '是' : '否'
  if (value == null) return '无'
  if (typeof value === 'string') return value
  return JSON.stringify(value, null, 2)
}
</script>

<template>
  <div class="page research-catalog">
    <SectionNav section="analytics" />
    <Breadcrumbs :current="meta?.label ?? '研究数据'" />
    <header class="page-header">
      <div><p class="eyebrow">Research details</p><h1 class="page-title">{{ meta?.label ?? '研究目录' }}</h1><p class="page-lede">{{ meta?.summary }} 当前共 {{ catalogItem?.total ?? '—' }} 个正式对象。<template v-if="browserPagesAvailable">按浏览器载荷预算分页，不抽样、不截断。</template><template v-else>完整底表保留在研究存储，Web 公开其口径、汇总结果和解释边界。</template></p></div>
    </header>
    <nav v-if="catalog" class="catalog-nav" aria-label="研究目录分类">
      <RouterLink v-for="item in catalog.collections" :key="item.collection" :to="item.route">{{ collectionMeta[item.collection]?.label ?? item.collection }}<span>{{ item.total }}</span></RouterLink>
        <RouterLink to="/analytics/research/charts">研究图表<span>→</span></RouterLink>
    </nav>
    <DataLoadErrorNotice v-if="loadError" :message="loadError" @retry="loadPageData" />
    <DataLoadingNotice v-else-if="!catalog || (browserPagesAvailable && !resultPage)" message="正在读取完整研究对象页…" />
    <section v-else-if="!browserPagesAvailable" class="publication-boundary panel">
      <p class="eyebrow">Analytics-only detail</p>
      <h2>完整观测底表不进入浏览器 Web Release。</h2>
      <p>
        {{ catalogItem?.total.toLocaleString('zh-CN') }} 个正式观测仍完整保存在当前 Analytics、DuckDB / Parquet 与 RDS；
        Web 通过指标定义、周期总体、比较、趋势、图表和报告呈现这些计算的公开结果，不复制逐行研究底表。
      </p>
      <div class="boundary-links">
        <RouterLink to="/analytics/research/metric-definitions">查看指标口径</RouterLink>
        <RouterLink to="/analytics/research/comparisons">查看周期比较</RouterLink>
        <RouterLink to="/analytics/research/charts">查看研究图表</RouterLink>
      </div>
    </section>
    <section v-else-if="resultPage" class="record-list">
      <article v-for="(item, index) in resultPage.items" :key="`${resultPage.page}-${index}`" class="record-card panel">
        <div><span>{{ (resultPage.page - 1) * resultPage.items.length + index + 1 }}</span><h2>{{ recordTitle(item) }}</h2><p>{{ recordSummary(item) }}</p></div>
        <ResearchDetails title="完整研究字段" summary="保留程序输出的完整当前对象">
          <dl class="field-list"><div v-for="([key, value]) in otherEntries(item)" :key="key"><dt>{{ fieldLabel(key) }}</dt><dd><pre v-if="typeof value === 'object' && value !== null">{{ formatted(value) }}</pre><template v-else>{{ formatted(value) }}</template></dd></div></dl>
          <div v-if="projectIds(item).length" class="project-links"><strong>项目下钻（{{ projectIds(item).length }}）</strong><div><RouterLink v-for="projectId in projectIds(item)" :key="projectId" :to="`/projects/${projectId}`">{{ projectNames.get(projectId) ?? '项目详情' }} →</RouterLink></div></div>
        </ResearchDetails>
      </article>
    </section>
    <nav v-if="resultPage" class="pagination" aria-label="研究对象分页"><button :disabled="page === 1" @click="page -= 1">上一页</button><span>第 {{ page }} / {{ resultPage.page_count }} 页</span><button :disabled="page === resultPage.page_count" @click="page += 1">下一页</button></nav>
  </div>
</template>

<style scoped>
.catalog-nav { display: flex; flex-wrap: wrap; gap: 8px; }
.catalog-nav a { display: flex; gap: 8px; padding: 7px 11px; border: 1px solid var(--line); border-radius: 999px; background: var(--surface); font-size: 12px; }
.catalog-nav a.router-link-active { border-color: var(--blue); color: var(--blue); }
.catalog-nav span { color: var(--ink-faint); font-family: var(--font-mono); }
.publication-boundary { padding: 24px; }
.publication-boundary h2 { margin: 5px 0 10px; }
.publication-boundary p { max-width: 820px; color: var(--ink-soft); }
.boundary-links { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 18px; }
.boundary-links a { padding: 7px 11px; border: 1px solid var(--line); border-radius: 999px; color: var(--blue); }
.record-list { display: grid; gap: 12px; }
.record-card { display: grid; gap: 18px; padding: 20px; }
.record-card > div:first-child > span { color: var(--blue); font-family: var(--font-mono); font-size: 11px; }
.record-card h2 { margin: 6px 0; overflow-wrap: anywhere; font-size: 20px; }
.record-card > div:first-child > p { margin: 0; color: var(--ink-soft); }
.field-list { margin: 0; }
.field-list > div { display: grid; grid-template-columns: minmax(130px, 0.3fr) minmax(0, 1fr); gap: 18px; padding: 9px 0; border-bottom: 1px solid var(--line); }
.field-list dt { color: var(--ink-faint); font-size: 12px; }
.field-list dd { margin: 0; overflow-wrap: anywhere; }
.field-list pre { max-height: 360px; margin: 0; overflow: auto; white-space: pre-wrap; font-size: 11px; }
.project-links { margin-top: 18px; }
.project-links > div { display: flex; flex-wrap: wrap; gap: 7px; margin-top: 8px; }
.project-links a { padding: 4px 7px; border: 1px solid var(--line); border-radius: 5px; color: var(--blue); font-size: 11px; }
.pagination { display: flex; gap: 14px; align-items: center; justify-content: center; }
.pagination button { padding: 8px 13px; border: 1px solid var(--line); border-radius: 999px; background: var(--surface); cursor: pointer; }
.pagination button:disabled { opacity: 0.45; }
.pagination span { color: var(--ink-faint); font-size: 12px; }
@media (max-width: 640px) { .field-list > div { grid-template-columns: 1fr; gap: 4px; } }
</style>
