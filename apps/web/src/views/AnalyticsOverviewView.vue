<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

import { labelDimensionValue } from '@/taxonomy/labels'
import DeferredAnalyticsChart from '@/components/charts/DeferredAnalyticsChart.vue'
import DataLoadErrorNotice from '@/components/data/DataLoadErrorNotice.vue'
import DataLoadingNotice from '@/components/data/DataLoadingNotice.vue'
import MeaningBoundary from '@/components/data/MeaningBoundary.vue'
import TimeScope from '@/components/data/TimeScope.vue'
import Breadcrumbs from '@/components/layout/Breadcrumbs.vue'
import SectionNav from '@/components/layout/SectionNav.vue'
import { loadOverview, type OverviewPayload } from '@/data/serving'

const overview = ref<OverviewPayload>()
const loadError = ref('')
async function loadPageData(): Promise<void> { loadError.value = ''; try { overview.value = await loadOverview() } catch (error) { loadError.value = error instanceof Error ? error.message : '无法读取总体统计。' } }
onMounted(loadPageData)
const lead = computed(() => {
  const group = overview.value?.distributions.find(row => row.dimension === 'primary_domain')
  if (!group?.items.length) return '查看各领域、用户和技术在已分析项目中的分布。'
  const examples = group.items.slice(0, 2).map(item =>
    labelDimensionValue(group.dimension, item.value) + '有 ' + item.count.toLocaleString('zh-CN') + ' 个')
  return '在 ' + group.sample_size.toLocaleString('zh-CN') + ' 个已分析项目中，' + examples.join('，') +
    '。占比仅反映名录样本。'
})
const asOf = computed(() => overview.value?.meta.source_snapshot_generated_at ?? overview.value?.meta.generated_at)
const chartIds = ['chart-snapshot-primary_domain', 'chart-snapshot-target_user', 'chart-snapshot-product_form', 'chart-snapshot-human_need', 'chart-snapshot-technical_domain', 'chart-snapshot-monetization_status']
</script>

<template>
  <div class="page analytics-overview">
    <SectionNav section="analytics" /><Breadcrumbs current="总体统计" />
    <header class="page-header"><div><p class="eyebrow">Overall statistics</p><h1 class="page-title">总体统计</h1><p class="page-lede">{{ lead }}</p></div></header>
    <DataLoadErrorNotice v-if="loadError" :message="loadError" @retry="loadPageData" />
    <DataLoadingNotice v-else-if="!overview" message="正在读取总体统计…" />
    <template v-if="overview">
      <TimeScope scope="cumulative" :period-end="asOf" :sample-count="overview.meta.analyzed_sample_size" :denominator="overview.meta.analyzed_sample_size" :data-updated-at="overview.meta.generated_at" />
      <MeaningBoundary />
      <DeferredAnalyticsChart chart-id="chart-iso_week-source-activity" />
      <section class="chart-list" aria-label="总体统计图表">
        <div v-for="chartId in chartIds" :key="chartId"><DeferredAnalyticsChart :chart-id="chartId" /></div>
      </section>
      <aside class="complete-data panel"><div><h2>完整数据与表格</h2><p>想看更多分类？进入图表目录搜索主题，展开表格或下载 CSV 进行比较。</p></div><RouterLink class="button" to="/analytics/research/charts">打开完整研究图表目录</RouterLink></aside>
    </template>
  </div>
</template>

<style scoped>
.chart-list > div { min-width: 0; }.chart-list { display: grid; grid-template-columns: repeat(2,minmax(0,1fr)); gap: 18px; }.complete-data { display: flex; gap: 20px; align-items: center; justify-content: space-between; padding: 24px; }.complete-data h2 { margin-bottom: 4px; }.complete-data p { margin: 0; color: var(--ink-soft); }
@media (max-width: 880px) { .chart-list { grid-template-columns: minmax(0,1fr); }.complete-data { align-items: flex-start; flex-direction: column; } }
</style>
