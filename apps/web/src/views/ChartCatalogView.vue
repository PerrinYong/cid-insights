<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

import DeferredAnalyticsChart from '@/components/charts/DeferredAnalyticsChart.vue'
import DataLoadErrorNotice from '@/components/data/DataLoadErrorNotice.vue'
import DataLoadingNotice from '@/components/data/DataLoadingNotice.vue'
import Breadcrumbs from '@/components/layout/Breadcrumbs.vue'
import SectionNav from '@/components/layout/SectionNav.vue'
import { loadChartIndex, type ChartIndexPayload } from '@/data/serving'

const index = ref<ChartIndexPayload>()
const loadError = ref('')
const family = ref('all')
const page = ref(1)
const families = computed(() => [...new Set(index.value?.charts.map((chart) => chart.family) ?? [])])
const filtered = computed(() => (index.value?.charts ?? []).filter((chart) => family.value === 'all' || chart.family === family.value))
const visible = computed(() => filtered.value.slice((page.value - 1) * 8, page.value * 8))
const pageCount = computed(() => Math.max(1, Math.ceil(filtered.value.length / 8)))

async function loadPageData(): Promise<void> {
  loadError.value = ''
  try { index.value = await loadChartIndex() } catch (error) { loadError.value = error instanceof Error ? error.message : '无法读取研究图表目录。' }
}
onMounted(loadPageData)
function changeFamily(): void { page.value = 1 }
</script>

<template>
  <div class="page chart-catalog">
    <SectionNav section="analytics" />
    <Breadcrumbs current="完整研究图表" />
    <header class="page-header"><div><p class="eyebrow">Research charts</p><h1 class="page-title">完整研究图表目录</h1><p class="page-lede">共 {{ index?.total ?? '—' }} 张正式图表。每张图都保留问题、口径、限制、数据表和 CSV 下载，不依赖悬停才能理解。</p></div></header>
    <div v-if="index" class="chart-filter panel"><label>图表类型<select v-model="family" @change="changeFamily"><option value="all">全部类型</option><option v-for="item in families" :key="item" :value="item">{{ item }}</option></select></label><span>{{ filtered.length }} 张图</span></div>
    <DataLoadErrorNotice v-if="loadError" :message="loadError" @retry="loadPageData" />
    <DataLoadingNotice v-else-if="!index" message="正在读取图表目录…" />
    <section v-else class="charts"><div v-for="chart in visible" :id="chart.chart_id" :key="chart.chart_id" class="chart-entry"><div><p class="eyebrow">{{ chart.family }}</p><h2>{{ chart.question }}</h2></div><DeferredAnalyticsChart :chart-id="chart.chart_id" /></div></section>
    <nav v-if="index" class="pagination" aria-label="图表分页"><button :disabled="page === 1" @click="page -= 1">上一页</button><span>第 {{ page }} / {{ pageCount }} 页</span><button :disabled="page === pageCount" @click="page += 1">下一页</button></nav>
  </div>
</template>

<style scoped>
.chart-filter { display: flex; gap: 20px; align-items: end; justify-content: space-between; padding: 14px 18px; }
.chart-filter label { display: grid; gap: 4px; color: var(--ink-faint); font-size: 12px; }
.chart-filter select { min-width: 180px; padding: 7px 9px; border: 1px solid var(--line); border-radius: 6px; background: var(--surface); }
.chart-filter span { color: var(--ink-faint); font-size: 12px; }
.charts { display: grid; gap: 28px; }
.chart-entry { scroll-margin-top: 84px; }
.chart-entry > div:first-child { margin-bottom: 10px; }
.chart-entry h2 { font-size: 20px; }
.pagination { display: flex; gap: 14px; align-items: center; justify-content: center; }
.pagination button { padding: 8px 13px; border: 1px solid var(--line); border-radius: 999px; background: var(--surface); cursor: pointer; }
.pagination button:disabled { opacity: 0.45; }
.pagination span { color: var(--ink-faint); font-size: 12px; }
</style>
