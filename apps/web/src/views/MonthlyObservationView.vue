<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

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
async function loadPageData(): Promise<void> { loadError.value = ''; try { overview.value = await loadOverview() } catch (error) { loadError.value = error instanceof Error ? error.message : '无法读取月度观察。' } }
onMounted(loadPageData)
const snapshotDate = computed(() => overview.value?.meta.source_snapshot_generated_at ?? overview.value?.meta.generated_at)
const latestComplete = computed(() => { if (!overview.value || !snapshotDate.value) return undefined; const month = snapshotDate.value.slice(0,7); return [...overview.value.monthly_collection].reverse().find((item) => item.month < month) })
const periodStart = computed(() => latestComplete.value ? `${latestComplete.value.month}-01T00:00:00+08:00` : undefined)
const periodEnd = computed(() => { if (!latestComplete.value) return undefined; const [year, month] = latestComplete.value.month.split('-').map(Number); return new Date(Date.UTC(year!, month!, 0, 15)).toISOString() })
const charts = ['chart-calendar_month-source-activity', 'chart-calendar_month-primary_domain', 'chart-calendar_month-target_user', 'chart-calendar_month-product_form', 'chart-calendar_month-technical_domain', 'chart-calendar_month-ai_role']
</script>

<template>
  <div class="page monthly-observation">
    <SectionNav section="analytics" /><Breadcrumbs current="月度观察" />
    <header class="page-header"><div><p class="eyebrow">Monthly observation</p><h1 class="page-title">月度观察</h1><p class="page-lede">按完整自然月查看新增收录项目的数量与构成。当前未结束月份不会与完整月份混在一起形成结论。</p></div></header>
    <DataLoadErrorNotice v-if="loadError" :message="loadError" @retry="loadPageData" />
    <DataLoadingNotice v-else-if="!overview" message="正在读取月度数据…" />
    <template v-if="overview && latestComplete">
      <TimeScope scope="monthly_increment" :period-start="periodStart" :period-end="periodEnd" :sample-count="latestComplete.count" :denominator="latestComplete.count" :data-updated-at="overview.meta.generated_at" :complete-period="true" />
      <section class="monthly-lead panel"><div><p class="eyebrow">Latest complete month</p><h2>{{ latestComplete.month }} 月度新增</h2><p>该月共有 <strong>{{ latestComplete.count.toLocaleString('zh-CN') }}</strong> 个项目进入上游名录。下方折线展示历月新增项目的变化，每个点对应一个月。</p></div><RouterLink class="button" :to="{ path: '/projects', query: { sort: 'collected_desc' } }">查看最近收录项目</RouterLink></section>
      <MeaningBoundary />
      <section class="chart-list" aria-label="月度观察图表"><div v-for="chart in charts" :key="chart"><DeferredAnalyticsChart :chart-id="chart" /></div></section>
      <section class="history panel"><header><h2>完整月度收录序列</h2><p>零值月份未必出现在上游记录中；当前未结束月份单独标注。</p></header><div tabindex="0" role="region" aria-label="完整月度收录数据表"><table><thead><tr><th>收录月份</th><th>新增项目</th><th>周期状态</th></tr></thead><tbody><tr v-for="point in [...overview.monthly_collection].reverse()" :key="point.month"><th scope="row">{{ point.month }}</th><td>{{ point.count.toLocaleString('zh-CN') }}</td><td>{{ point.month === snapshotDate?.slice(0,7) ? '未完整月份' : '完整月份' }}</td></tr></tbody></table></div></section>
    </template>
  </div>
</template>

<style scoped>
.monthly-lead { display: flex; gap: 24px; align-items: center; justify-content: space-between; padding: 24px; border-left: 3px solid var(--gold); }.monthly-lead h2 { margin-bottom: 6px; font-size: 30px; }.monthly-lead p:last-child { margin: 0; color: var(--ink-soft); }.chart-list { display: grid; grid-template-columns: repeat(2,minmax(0,1fr)); gap: 18px; }.history { overflow: hidden; }.history header { padding: 20px; }.history header p { margin: 0; color: var(--ink-soft); }.history > div { max-height: 520px; overflow: auto; border-top: 1px solid var(--line); }.history table { width: 100%; border-collapse: collapse; }.history th,.history td { padding: 10px 20px; border-bottom: 1px solid var(--line); text-align: left; }.history thead th { position: sticky; top: 0; background: var(--surface); }
@media (max-width: 880px) { .chart-list { grid-template-columns: 1fr; }.monthly-lead { align-items: flex-start; flex-direction: column; } }
</style>
