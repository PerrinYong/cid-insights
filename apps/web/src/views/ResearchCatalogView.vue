<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'

import DataLoadErrorNotice from '@/components/data/DataLoadErrorNotice.vue'
import DataLoadingNotice from '@/components/data/DataLoadingNotice.vue'
import Breadcrumbs from '@/components/layout/Breadcrumbs.vue'
import SectionNav from '@/components/layout/SectionNav.vue'
import { directionText, researchFields } from '@/content/research-fields'
import { chartMetricText, chartValueText } from '@/content/chart-reading'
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
  if (typeof item.metric_id === 'string') return chartMetricText(item.metric_id)
  const period = item.period as { period_id?: string } | undefined
  return period?.period_id ? chartValueText('period', period.period_id) + '收录情况' : '项目统计'
}

function recordSummary(item: Record<string, unknown>): string {
  if (typeof item.share_change_pp === 'number') return `占比从 ${chartValueText('share', item.baseline_share)} 变为 ${chartValueText('share', item.recent_share)}，相差 ${Math.abs(item.share_change_pp).toFixed(1)} 个百分点。`
  if (typeof item.direction === 'string') return `${directionText(item.direction)} · ${chartValueText('evidence_grade', item.evidence_grade)}`
  if (typeof item.count === 'number') return `共 ${item.denominator} 个项目，其中 ${item.count} 个属于此类。`
  if (typeof item.total_project_count === 'number') return `共收录 ${item.total_project_count} 个项目，涉及 ${item.developer_count} 位开发者。`
  if (Array.isArray(item.observation_ids)) return `共记录 ${item.observation_ids.length} 期数据。`
  return '展开查看哪些项目会被计入，以及信息不完整时怎样计算。'
}

function projectIds(item: Record<string, unknown>): string[] { return Array.isArray(item.project_ids) ? item.project_ids.map(String) : [] }
</script>

<template>
  <div class="page research-catalog">
    <SectionNav section="analytics" />
    <Breadcrumbs :current="meta?.label ?? '研究数据'" />
    <header class="page-header">
      <div><p class="eyebrow">数据与趋势</p><h1 class="page-title">{{ meta?.label ?? '研究目录' }}</h1><p class="page-lede">{{ meta?.summary }} 共 {{ catalogItem?.total ?? '—' }} 条记录。</p></div>
    </header>
    <nav v-if="catalog" class="catalog-nav" aria-label="研究目录分类">
      <RouterLink v-for="item in catalog.collections" :key="item.collection" :to="item.route">{{ collectionMeta[item.collection]?.label ?? item.collection }}<span>{{ item.total }}</span></RouterLink>
        <RouterLink to="/analytics/research/charts">研究图表<span>→</span></RouterLink>
    </nav>
    <DataLoadErrorNotice v-if="loadError" :message="loadError" @retry="loadPageData" />
    <DataLoadingNotice v-else-if="!catalog || (browserPagesAvailable && !resultPage)" message="正在读取统计详情…" />
    <section v-else-if="!browserPagesAvailable" class="publication-boundary panel">
      <p class="eyebrow">统计说明</p>
      <h2>如何查看各期的统计结果？</h2>
      <p>
        {{ catalogItem?.total.toLocaleString('zh-CN') }} 条观测用于计算汇总结果。选择下方入口，查看指标含义、各期差异或图表。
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
        <ResearchDetails title="统计详情" summary="查看样本范围、统计方法与限制">
          <dl class="field-list"><div v-for="([label, value], fieldIndex) in researchFields(item)" :key="fieldIndex"><dt>{{ label }}</dt><dd>{{ value }}</dd></div></dl>
          <div v-if="projectIds(item).length" class="project-links"><strong>相关项目（{{ projectIds(item).length }}）</strong><div><RouterLink v-for="projectId in projectIds(item)" :key="projectId" :to="`/projects/${projectId}`">{{ projectNames.get(projectId) ?? '项目详情' }} →</RouterLink></div></div>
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
.field-list dd { white-space: pre-line; margin: 0; overflow-wrap: anywhere; }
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
