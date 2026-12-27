<script setup lang="ts">
import { computed, nextTick, onMounted, ref, watch } from 'vue'

import { useRoute, useRouter } from 'vue-router'
import { chartPageSize, pagination } from '@/seo/pages'
import { chartFamilyName, chartTopic } from '@/content/metric-labels'
import DeferredAnalyticsChart from '@/components/charts/DeferredAnalyticsChart.vue'
import DataLoadErrorNotice from '@/components/data/DataLoadErrorNotice.vue'
import DataLoadingNotice from '@/components/data/DataLoadingNotice.vue'
import Breadcrumbs from '@/components/layout/Breadcrumbs.vue'
import SectionNav from '@/components/layout/SectionNav.vue'
import { loadChartIndex, type ChartIndexPayload } from '@/data/serving'

const route = useRoute()
const router = useRouter()
const search = ref('')
const index = ref<ChartIndexPayload>()
const loadError = ref('')
const family = ref('all')
const page = ref(pagination(route.path, route.query) || 1)
const families = computed(() => [...new Set(index.value?.charts.map((chart) => chart.family) ?? [])])
const filtered = computed(() => (index.value?.charts ?? []).filter((chart) => {
  const topic = chartTopic(chart.dataset_id)
  return (family.value === 'all' || chart.family === family.value)
    && (topic.title + topic.question).toLowerCase().includes(search.value.trim().toLowerCase())
}))
const visible = computed(() => filtered.value.slice((page.value - 1) * chartPageSize, page.value * chartPageSize))
const pageCount = computed(() => Math.max(1, Math.ceil(filtered.value.length / chartPageSize)))
const filtering = computed(() => family.value !== 'all' || !!search.value)
function locationFor(next: number) {
  return { query: { ...route.query, page: next > 1 ? String(next) : undefined } }
}

async function loadPageData(): Promise<void> {
  loadError.value = ''
  try { index.value = await loadChartIndex() } catch (error) { loadError.value = error instanceof Error ? error.message : '无法读取研究图表目录。' }
}
onMounted(loadPageData)
watch([family, search], () => {
  page.value = 1
  if (route.query.page || route.hash) void router.replace(locationFor(1))
}, { flush: 'sync' })
watch([index, () => route.query.page], () => {
  if (!index.value || filtering.value || route.hash) return
  const next = pagination(route.path, route.query)
  if (!next || next > pageCount.value) void router.replace(locationFor(1))
  else page.value = next
})
watch([index, () => route.hash], async () => {
  const id = route.hash.slice(1)
  const position = index.value?.charts.findIndex(chart => chart.chart_id === id) ?? -1
  if (position < 0) return
  family.value = 'all'
  search.value = ''
  page.value = Math.floor(position / chartPageSize) + 1
  await nextTick()
  document.getElementById(id)?.scrollIntoView()
})
function turnPage(offset: number) {
  page.value += offset
  document.getElementById('chart-filter')?.scrollIntoView()
}
</script>

<template>
  <div class="page chart-catalog">
    <SectionNav section="analytics" />
    <Breadcrumbs current="完整研究图表" />
    <header class="page-header"><div><p class="eyebrow">数据与趋势</p><h1 class="page-title">完整研究图表目录</h1><p class="page-lede">从 {{ index?.total ?? '—' }} 张图里找一个问题。选择图表类型或输入“用户”“收费”“技术”等关键词，再展开数据核对具体项目。</p></div></header>
    <div v-if="index" id="chart-filter" class="chart-filter panel">
      <label>想了解什么？<input v-model="search" type="search" placeholder="搜索图表主题或问题" /></label>
      <label>图表类型<select v-model="family"><option value="all">全部类型</option><option v-for="item in families" :key="item" :value="item">{{ chartFamilyName(item) }}</option></select></label>
      <span role="status">{{ filtered.length ? filtered.length + ' 张图' : '没有匹配的图表，请更换关键词或类型。' }}</span>
    </div>
    <DataLoadErrorNotice v-if="loadError" :message="loadError" @retry="loadPageData" />
    <DataLoadingNotice v-else-if="!index" message="正在读取图表目录…" />
    <section v-else class="charts"><div v-for="chart in visible" :id="chart.chart_id" :key="chart.chart_id" class="chart-entry"><h2 class="sr-only">{{ chartTopic(chart.dataset_id).title }}</h2><DeferredAnalyticsChart :chart-id="chart.chart_id" /></div></section>
    <nav v-if="index && filtered.length" class="pagination" aria-label="图表分页">
      <RouterLink v-if="!filtering && page > 1" rel="prev" :to="locationFor(page - 1)">上一页</RouterLink>
      <button v-else :disabled="page === 1" @click="turnPage(-1)">上一页</button>
      <span>第 {{ page }} / {{ pageCount }} 页</span>
      <RouterLink v-if="!filtering && page < pageCount" rel="next" :to="locationFor(page + 1)">下一页</RouterLink>
      <button v-else :disabled="page === pageCount" @click="turnPage(1)">下一页</button>
    </nav>
  </div>
</template>

<style scoped>
.chart-filter { scroll-margin-top: 140px; display: flex; flex-wrap: wrap; gap: 20px; align-items: end; justify-content: space-between; padding: 14px 18px; }
.chart-filter label { display: grid; gap: 4px; color: var(--ink-faint); font-size: 12px; }
.chart-filter label:first-child { flex: 1 1 260px; }
.chart-filter input, .chart-filter select { min-height: 44px; font-size: 16px; color: var(--ink); min-width: 180px; padding: 7px 9px; border: 1px solid var(--line); border-radius: 6px; background: var(--surface); }
.chart-filter span { color: var(--ink-faint); font-size: 12px; }
.charts { display: grid; gap: 28px; }
.chart-entry { min-width: 0; scroll-margin-top: 140px; }
.chart-entry > div:first-child { margin-bottom: 10px; }
.chart-entry h2 { font-size: 20px; }
.pagination { display: flex; gap: 14px; align-items: center; justify-content: center; }
.pagination a, .pagination button { padding: 8px 13px; border: 1px solid var(--line); border-radius: 999px; background: var(--surface); cursor: pointer; }
.pagination button:disabled { opacity: 0.45; }
.pagination span { color: var(--ink-faint); font-size: 12px; }
</style>
