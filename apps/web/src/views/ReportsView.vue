<script setup lang="ts">
import { computed, onMounted, ref, shallowRef } from 'vue'
import { useRoute } from 'vue-router'

import DataLoadErrorNotice from '@/components/data/DataLoadErrorNotice.vue'
import DataLoadingNotice from '@/components/data/DataLoadingNotice.vue'
import MeaningBoundary from '@/components/data/MeaningBoundary.vue'
import SectionNav from '@/components/layout/SectionNav.vue'
import ReportCard from '@/components/reports/ReportCard.vue'
import { recordOutbound } from '@/analytics'
import {
  loadMacroReportIndex,
  loadReports,
  type MacroReportIndexPayload,
  type ReportsPayload,
} from '@/data/serving'

const route = useRoute()
const macroReports = shallowRef<MacroReportIndexPayload>()
const digests = shallowRef<ReportsPayload>()
const loadError = ref('')
const digestError = ref('')
async function loadPageData() {
  loadError.value = ''
  try { macroReports.value = await loadMacroReportIndex() }
  catch { loadError.value = '暂时无法读取报告目录。' }
}
async function loadDigest() {
  digestError.value = ''
  try { digests.value = await loadReports() }
  catch { digestError.value = '近期项目观察暂时无法读取。' }
}
onMounted(() => {
  void loadPageData()
  void loadDigest()
})

const selectedType = computed(() => typeof route.query.type === 'string' ? route.query.type : 'all')
const publicReports = computed(() => (macroReports.value?.reports ?? []).filter((report) => report.report_type !== 'weekly'))
const visibleReports = computed(() => publicReports.value.filter((report) => selectedType.value === 'all' || report.report_type === selectedType.value))
const digest = computed(() => digests.value?.reports[0])
const typeTitle = computed(() => ({ monthly: '月度报告', trend: '长期趋势报告', topic: '专题研究' } as Record<string,string>)[selectedType.value] ?? '全部分析报告')
</script>

<template>
  <div class="page reports-page">
    <SectionNav section="reports" :show-topic="publicReports.some((item) => item.report_type === 'topic')" />
    <header class="page-header"><div><h1 class="page-title">分析报告</h1><p class="page-lede">读月报了解当月新增，读趋势报告比较前后变化。先看结论，再核对案例和依据。</p></div></header>
    <DataLoadErrorNotice v-if="loadError" :message="loadError" @retry="loadPageData" />
    <DataLoadingNotice v-else-if="!macroReports" message="正在读取经过验证的报告…" />

    <template v-if="macroReports">
      <section>
        <aside class="report-intro" aria-label="时间和样本范围">
          <h2>{{ typeTitle }}</h2>
          <p>{{ visibleReports.length }} 份公开正式报告 · 每份报告单独标明收录时段，具体比较范围见各条结论。</p>
        </aside>
        <div v-if="visibleReports.length" class="report-grid"><ReportCard v-for="report in visibleReports" :key="report.report_id" :report="report" :version="macroReports.data_version" /></div>
        <div v-else class="empty-report panel"><h3>当前没有这一类型的正式报告</h3><p>可以先阅读已有的月度与长期趋势报告。</p><RouterLink class="button" to="/reports">查看全部报告</RouterLink></div>
      </section>

      <div v-if="digestError"><DataLoadErrorNotice :message="digestError" @retry="loadDigest" /></div>
      <section v-else-if="digest" class="digest panel">
        <div><h2>近期项目观察</h2><p>{{ digest.summary }}</p><small>{{ digest.selection_note }}</small></div>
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
        <a class="text-link" href="https://perrinyong.com/" target="_blank" rel="noopener noreferrer" @click="recordOutbound($event, 'author')">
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
.report-intro { display: flex; flex-wrap: wrap; gap: 8px 22px; align-items: baseline; margin-bottom: 14px; }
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
