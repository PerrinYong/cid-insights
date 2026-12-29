<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useDetailHead } from '@/seo/head'
import { datasetPage } from '@/seo/pages'

import DataLoadErrorNotice from '@/components/data/DataLoadErrorNotice.vue'
import DataLoadingNotice from '@/components/data/DataLoadingNotice.vue'
import Breadcrumbs from '@/components/layout/Breadcrumbs.vue'
import SectionNav from '@/components/layout/SectionNav.vue'
import { chartTopic } from '@/content/metric-labels'
import { chartCellText, chartColumnLabel } from '@/content/chart-reading'
import RelatedProjects from '@/components/projects/RelatedProjects.vue'
import ResearchProjectsLink from '@/components/projects/ResearchProjectsLink.vue'
import ResearchDetails from '@/components/presentation/ResearchDetails.vue'
import {
  loadChartDatasetPage,
  type ResearchResultPage,
} from '@/data/serving'

const route = useRoute()
const resultPage = ref<ResearchResultPage>()
const table = ref<HTMLElement>()
watch(table, el => { if (el) el.scrollLeft = history.state?.chartLeft ?? 0 }, { flush: 'post' })
function rememberColumn(event: MouseEvent) {
  if ((event.target as Element).closest('a'))
    history.replaceState({ ...history.state, chartLeft: table.value?.scrollLeft }, '')
}
const serverPage = ref(Number(history.state?.chartPage) || 1)
const localPage = ref(Number(history.state?.chartSlice) || 1)
const loadError = ref('')
const rowPageSize = 50

const datasetId = computed(() => String(route.params.datasetId))
const localPageCount = computed(() =>
  Math.max(1, Math.ceil((resultPage.value?.items.length ?? 0) / rowPageSize)),
)
const rows = computed(() =>
  (resultPage.value?.items ?? []).slice(
    (localPage.value - 1) * rowPageSize,
    localPage.value * rowPageSize,
  ),
)
const columns = computed(() => [
  ...new Set(rows.value.flatMap((row) => Object.keys(row).filter((key) => !['project_ids', 'comparison_id', 'ci_span'].includes(key)))),
])

async function loadPageData(): Promise<void> {
  loadError.value = ''
  resultPage.value = undefined
  try {
    const payload = await loadChartDatasetPage(datasetId.value, serverPage.value)
    resultPage.value = payload
  } catch (error) {
    loadError.value = error instanceof Error ? error.message : '无法读取完整图表数据。'
  }
}

watch(datasetId, () => { serverPage.value = 1; localPage.value = 1; void loadPageData() })
watch(serverPage, () => { localPage.value = 1; void loadPageData() })
watch([serverPage, localPage], ([chartPage, chartSlice]) => history.replaceState({ ...history.state, chartPage, chartSlice }, ''))
void loadPageData()

function projectIds(row: Record<string, unknown>): string[] { return Array.isArray(row.project_ids) ? row.project_ids.map(String) : [] }

useDetailHead(
  () => resultPage.value ? datasetPage(datasetId.value) : undefined,
  () => loadError.value,
)
</script>

<template>
  <div class="page chart-dataset">
    <SectionNav section="analytics" />
    <Breadcrumbs current="完整图表数据" />
    <header class="page-header"><div><p class="eyebrow">图表明细</p><h1 class="page-title">完整图表数据</h1><p class="page-lede">{{ chartTopic(datasetId).question }} 查看各项数值和对应项目，核对图中没有展开的部分。</p></div></header>
    <DataLoadErrorNotice v-if="loadError" :message="loadError" @retry="loadPageData" />
    <DataLoadingNotice v-else-if="!resultPage" message="正在读取完整图表数据页…" />
    <template v-else>
      <div class="dataset-meta panel"><span>主题</span><strong>{{ chartTopic(datasetId).title }}</strong><span>第 {{ serverPage }} / {{ resultPage.page_count }}</span></div>
      <section ref="table" class="dataset-table panel" @click.capture="rememberColumn"><table>
        <thead><tr><th v-for="column in columns" :key="column">{{ chartColumnLabel(column, datasetId) }}</th><th>项目</th></tr></thead>
        <tbody><tr v-for="(row, index) in rows" :key="index">
          <td v-for="column in columns" :key="column">{{ chartCellText(column, row[column], datasetId) }}</td>
          <td class="actions">
            <ResearchProjectsLink :collection="datasetId" :row="row" />
            <ResearchDetails lazy v-if="projectIds(row).length" :title="`${projectIds(row).length} 个项目`" summary="查看项目"><RelatedProjects :ids="projectIds(row)" /></ResearchDetails><span v-else>—</span>
          </td>
        </tr></tbody>
      </table></section>
      <nav class="pagination" aria-label="数据集分页"><button :disabled="serverPage === 1 && localPage === 1" @click="localPage > 1 ? localPage -= 1 : serverPage -= 1">上一页</button><span>分组 {{ serverPage }} / {{ resultPage.page_count }} · 页码 {{ localPage }} / {{ localPageCount }}</span><button :disabled="serverPage === resultPage.page_count && localPage === localPageCount" @click="localPage < localPageCount ? localPage += 1 : serverPage += 1">下一页</button></nav>
    </template>
  </div>
</template>

<style scoped>
.dataset-meta { display: flex; flex-wrap: wrap; gap: 12px 24px; padding: 14px 18px; }
.dataset-meta span { color: var(--ink-faint); font-size: 13px; }
.dataset-meta strong { overflow-wrap: anywhere; font-family: var(--font-mono); }
.dataset-table { overflow: auto; }
.actions { min-width: 230px; }
.dataset-table table { width: 100%; min-width: 900px; border-collapse: collapse; }
.dataset-table th, .dataset-table td { padding: 9px 11px; border-bottom: 1px solid var(--line); text-align: left; font-size: 13px; vertical-align: top; }
.dataset-table th { position: sticky; top: 0; color: var(--ink-faint); background: var(--surface); }

.pagination { display: flex; gap: 14px; align-items: center; justify-content: center; }
.pagination button { padding: 8px 13px; border: 1px solid var(--line); border-radius: 999px; background: var(--surface); cursor: pointer; }
.pagination button:disabled { opacity: 0.45; }
.pagination span { color: var(--ink-faint); font-size: 13px; }
</style>
