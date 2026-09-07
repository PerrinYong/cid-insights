<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'

import DataLoadErrorNotice from '@/components/data/DataLoadErrorNotice.vue'
import DataLoadingNotice from '@/components/data/DataLoadingNotice.vue'
import MeaningBoundary from '@/components/data/MeaningBoundary.vue'
import TimeScope from '@/components/data/TimeScope.vue'
import SectionNav from '@/components/layout/SectionNav.vue'
import ReportCard from '@/components/reports/ReportCard.vue'
import {
  loadMacroReportIndex,
  loadReports,
  type MacroReportIndexPayload,
  type ReportsPayload,
} from '@/data/serving'

const route = useRoute()
const macroReports = ref<MacroReportIndexPayload>()
const digests = ref<ReportsPayload>()
const loadError = ref('')
async function loadPageData(): Promise<void> { loadError.value = ''; try { [macroReports.value, digests.value] = await Promise.all([loadMacroReportIndex(), loadReports()]) } catch (error) { loadError.value = error instanceof Error ? error.message : '无法读取分析报告。' } }
onMounted(loadPageData)

const selectedType = computed(() => typeof route.query.type === 'string' ? route.query.type : 'all')
const publicReports = computed(() => (macroReports.value?.reports ?? []).filter((report) => report.report_type !== 'weekly'))
const visibleReports = computed(() => publicReports.value.filter((report) => selectedType.value === 'all' || report.report_type === selectedType.value))
const latest = computed(() => publicReports.value[0])
const digest = computed(() => digests.value?.reports[0])
const typeTitle = computed(() => ({ monthly: '月度报告', trend: '长期趋势报告', topic: '专题研究' } as Record<string,string>)[selectedType.value] ?? '全部分析报告')
</script>

<template>
  <div class="page reports-page">
    <SectionNav section="reports" :show-topic="publicReports.some((item) => item.report_type === 'topic')" />
    <header class="page-header"><div><p class="eyebrow">Analysis reports</p><h1 class="page-title">分析报告</h1><p class="page-lede">把经过验证的数据、趋势、代表项目、替代解释和限制组织成可连续阅读的结论。公众页面只呈现分析结果，不展示内部生产方法。</p></div></header>
    <DataLoadErrorNotice v-if="loadError" :message="loadError" @retry="loadPageData" />
    <DataLoadingNotice v-else-if="!macroReports || !digests" message="正在读取经过验证的报告…" />

    <template v-if="macroReports && digests">
      <TimeScope v-if="latest" :scope="latest.report_type === 'monthly' ? 'monthly_increment' : 'trend'" :period-start="latest.period_start" :period-end="latest.period_end" :data-updated-at="latest.generated_at" />
      <TimeScope v-else scope="snapshot" :as-of="digests.meta.source_snapshot_generated_at ?? digests.meta.generated_at" :sample-count="digests.meta.sample_size" :data-updated-at="digests.meta.generated_at" />
      <section class="report-intro panel"><div><p class="eyebrow">Published results</p><h2>{{ publicReports.length }} 份公开正式报告</h2><p>月度报告解释完整自然月内的新增收录样本；长期趋势报告比较多个完整月份。周度报告不再作为公众产品展示，但历史成果仍保留在权威存储中。</p></div><dl><div><dt>月度报告</dt><dd>{{ publicReports.filter((item) => item.report_type === 'monthly').length }}</dd></div><div><dt>长期趋势</dt><dd>{{ publicReports.filter((item) => item.report_type === 'trend').length }}</dd></div><div><dt>专题研究</dt><dd>{{ publicReports.filter((item) => item.report_type === 'topic').length }}</dd></div></dl></section>

      <section>
        <header class="section-heading"><div><p class="eyebrow">Report library</p><h2>{{ typeTitle }}</h2><p>每份报告显示分析窗口、执行摘要和结论数量；进入详情后可回到引用的数据和项目。</p></div></header>
        <div v-if="visibleReports.length" class="report-grid"><ReportCard v-for="report in visibleReports" :key="report.report_id" :report="report" /></div>
        <div v-else class="empty-report panel"><h3>当前没有这一类型的正式报告</h3><p>只有存在经过确定性校验的正式成果时，分类才会展示内容。</p><RouterLink class="button" to="/reports">查看全部报告</RouterLink></div>
      </section>

      <section v-if="digest" class="digest panel">
        <div><p class="eyebrow">Current project digest</p><h2>近期项目观察</h2><p>{{ digest.summary }}</p><small>{{ digest.selection_note }}</small></div>
        <dl><div><dt>项目</dt><dd>{{ digest.project_count }}</dd></div><div><dt>结论</dt><dd>{{ digest.claim_count }}</dd></div><div><dt>证据覆盖</dt><dd>{{ new Intl.NumberFormat('zh-CN', { style: 'percent', maximumFractionDigits: 1 }).format(digest.evidence_coverage) }}</dd></div></dl>
        <div class="digest__projects"><RouterLink v-for="project in digest.projects.slice(0,6)" :key="project.project_id" :to="`/projects/${project.project_id}`">{{ project.project_name }} <span aria-hidden="true">→</span></RouterLink></div>
      </section>

      <MeaningBoundary />
    </template>
  </div>
</template>

<style scoped>
.reports-page { gap: 34px; }.report-intro { display: grid; grid-template-columns: 1fr auto; gap: 34px; align-items: center; padding: clamp(24px,4vw,42px); border-top: 3px solid var(--ink); }.report-intro h2 { font-size: 34px; }.report-intro p:last-child { margin: 0; color: var(--ink-soft); }.report-intro dl { display: grid; grid-template-columns: repeat(3,110px); margin: 0; }.report-intro dl div { padding: 15px; border-left: 1px solid var(--line); }.report-intro dt { color: var(--ink-faint); font-size: 10px; }.report-intro dd { margin: 2px 0 0; font-family: var(--font-mono); font-size: 26px; font-weight: 800; }.report-grid { display: grid; grid-template-columns: repeat(2,minmax(0,1fr)); gap: 14px; }.empty-report { padding: 28px; }.empty-report p { color: var(--ink-soft); }.digest { display: grid; grid-template-columns: minmax(0,1fr) auto; gap: 24px; padding: 24px; }.digest h2 { font-size: 28px; }.digest p { color: var(--ink-soft); }.digest small { color: var(--ink-faint); }.digest dl { display: grid; grid-template-columns: repeat(3,100px); margin: 0; }.digest dl div { padding: 12px; border-left: 1px solid var(--line); }.digest dt { color: var(--ink-faint); font-size: 9px; }.digest dd { margin: 0; font-family: var(--font-mono); font-size: 20px; font-weight: 700; }.digest__projects { grid-column: 1/-1; display: flex; gap: 8px; flex-wrap: wrap; padding-top: 15px; border-top: 1px solid var(--line); }.digest__projects a { padding: 5px 9px; border-radius: 999px; color: var(--blue); background: var(--blue-soft); font-size: 11px; }
@media (max-width: 820px) { .report-intro,.digest { grid-template-columns: 1fr; }.report-intro dl,.digest dl { grid-template-columns: repeat(3,1fr); }.report-grid { grid-template-columns: 1fr; } }
</style>
