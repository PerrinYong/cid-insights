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
const latest = computed(() => visibleReports.value[0])
const digest = computed(() => digests.value?.reports[0])
const typeTitle = computed(() => ({ monthly: '月度报告', trend: '长期趋势报告', topic: '专题研究' } as Record<string,string>)[selectedType.value] ?? '全部分析报告')
</script>

<template>
  <div class="page reports-page">
    <SectionNav section="reports" :show-topic="publicReports.some((item) => item.report_type === 'topic')" />
    <header class="page-header"><div><p class="eyebrow">Analysis reports</p><h1 class="page-title">分析报告</h1><p class="page-lede">想知道最近新出现了哪些做法，读月报。想判断变化是否持续，读长期趋势报告。</p></div></header>
    <DataLoadErrorNotice v-if="loadError" :message="loadError" @retry="loadPageData" />
    <DataLoadingNotice v-else-if="!macroReports || !digests" message="正在读取经过验证的报告…" />

    <template v-if="macroReports && digests">
      <TimeScope v-if="latest" :scope="latest.report_type === 'monthly' ? 'monthly_increment' : 'trend'" :period-start="latest.period_start" :period-end="latest.period_end" :data-updated-at="latest.generated_at" />
      <TimeScope v-else scope="snapshot" :as-of="digests.meta.source_snapshot_generated_at ?? digests.meta.generated_at" :sample-count="digests.meta.sample_size" :data-updated-at="digests.meta.generated_at" />
      <section class="report-intro">
        <h2>{{ publicReports.length }} 份公开正式报告</h2>
        <p>月报聚焦一个自然月，也会引用跨月比较。具体时段以每条结论为准。</p>
      </section>

      <section>
        <header class="section-heading"><div><h2>{{ typeTitle }}</h2></div></header>
        <div v-if="visibleReports.length" class="report-grid"><ReportCard v-for="report in visibleReports" :key="report.report_id" :report="report" /></div>
        <div v-else class="empty-report panel"><h3>当前没有这一类型的正式报告</h3><p>可以先阅读已有的月度与长期趋势报告。</p><RouterLink class="button" to="/reports">查看全部报告</RouterLink></div>
      </section>

      <section v-if="digest" class="digest panel">
        <div><p class="eyebrow">Current project digest</p><h2>近期项目观察</h2><p>{{ digest.summary }}</p><small>{{ digest.selection_note }}</small></div>
        <dl><div><dt>项目</dt><dd>{{ digest.project_count }}</dd></div><div><dt>结论</dt><dd>{{ digest.claim_count }}</dd></div><div><dt>证据覆盖</dt><dd>{{ new Intl.NumberFormat('zh-CN', { style: 'percent', maximumFractionDigits: 1 }).format(digest.evidence_coverage) }}</dd></div></dl>
        <div class="digest__projects"><RouterLink v-for="project in digest.projects.slice(0,6)" :key="project.project_id" :to="`/projects/${project.project_id}`">{{ project.project_name }} <span aria-hidden="true">→</span></RouterLink></div>
      </section>

      <MeaningBoundary />

      <aside class="about-project" aria-labelledby="about-project-title">
        <div>
          <h2 id="about-project-title">关于 CID Insights</h2>
          <p>CID Insights 由石心（Perrin Yong）构建和维护。他是一名跨平台软件工程师与产品构建者，专注于开发者工具和可靠的 AI Agent 系统。</p>
          <p>在这个项目里，他把社区名录中的公开资料整理成可检索、可比较的产品分析，让读者能从一条趋势回到具体项目，核对判断的依据。</p>
        </div>
        <a class="text-link" href="https://perrinyong.com/" target="_blank" rel="noopener noreferrer">
          阅读石心的博客 <span aria-hidden="true">↗</span>
        </a>
      </aside>
    </template>
  </div>
</template>

<style scoped>
.reports-page { gap: 26px; }
.about-project { display: flex; flex-wrap: wrap; align-items: center; gap: 12px 32px; font-size: 14px; }
.about-project > div { flex: 1 1 580px; min-width: 0; }
.about-project h2 { margin: 0 0 6px; font-size: 16px; }
.about-project p { margin: 0; color: var(--ink-soft); line-height: 1.75; }
.about-project a { padding: 8px 0; }
.report-intro { display: flex; flex-wrap: wrap; gap: 8px 22px; align-items: baseline; padding-block: 18px; border-block: 1px solid var(--line); }
.report-intro h2 { margin: 0; font-size: 18px; }
.report-intro p { margin: 0; color: var(--ink-soft); font-size: 14px; }
.report-grid { display: grid; grid-template-columns: repeat(2,minmax(0,1fr)); gap: 14px; }
.empty-report { padding: 28px; }
.empty-report p { color: var(--ink-soft); }
.digest { display: grid; grid-template-columns: minmax(0,1fr) auto; gap: 24px; padding: 24px; }
.digest h2 { font-size: 28px; }
.digest p { color: var(--ink-soft); }
.digest small { color: var(--ink-faint); }
.digest dl { display: grid; grid-template-columns: repeat(3,100px); margin: 0; }
.digest dl div { padding: 12px; border-left: 1px solid var(--line); }
.digest dt { color: var(--ink-faint); font-size: 13px; }
.digest dd { margin: 0; font-family: var(--font-mono); font-size: 20px; font-weight: 700; }
.digest__projects { grid-column: 1/-1; display: flex; gap: 8px; flex-wrap: wrap; padding-top: 15px; border-top: 1px solid var(--line); }
.digest__projects a { padding: 5px 9px; border-radius: 999px; color: var(--blue); background: var(--blue-soft); font-size: 13px; }
@media (max-width: 820px) {
  .digest, .report-grid { grid-template-columns: minmax(0, 1fr); }
  .digest dl { grid-template-columns: repeat(3,minmax(0,1fr)); }
}
</style>
