<script setup lang="ts">
import type { MacroReportIndexPayload } from '@/data/serving'
import { computed } from 'vue'
import { reportTopic } from '@/seo/report-topics'

type Report = MacroReportIndexPayload['reports'][number]
const props = defineProps<{ report: Report; version?: string }>()
const topic = computed(() => reportTopic(props.report, props.version ?? ''))

function typeLabel(type: Report['report_type']): string {
  return ({ monthly: '月度报告', trend: '长期趋势', quarterly: '季度报告', topic: '专题研究', weekly: '周度报告' } as const)[type]
}
</script>

<template>
  <RouterLink class="report-card panel" :to="`/reports/${report.report_id}`">
    <div class="report-card__meta"><span>{{ typeLabel(report.report_type) }}</span><span>{{ report.period_start }}—{{ report.period_end }}</span></div>
    <div>
      <div v-if="topic" class="report-topic">{{ topic }}</div>
      <h3>{{ report.title }}</h3>
    </div>
    <p>{{ report.executive_summary }}</p>
    <footer><span>{{ report.claim_count }} 条核心结论</span><strong>阅读完整报告 <span aria-hidden="true">→</span></strong></footer>
  </RouterLink>
</template>

<style scoped>
.report-card { display: grid; grid-template-rows: auto auto 1fr auto; min-height: 250px; gap: 14px; align-content: start; padding: 22px; transition: border-color 160ms ease, transform 160ms ease; }
.report-card:hover { border-color: var(--blue); transform: translateY(-2px); }
.report-card__meta, .report-card footer { display: flex; flex-wrap: wrap; gap: 8px; justify-content: space-between; color: var(--ink-faint); font-size: 13px; }
.report-card__meta span:first-child { color: var(--blue); font-weight: 700; }
.report-card h3 { margin: 0; font-size: 22px; }
.report-topic { color: var(--ink-soft); font-size: 14px; line-height: 1.65; margin-bottom: 8px; }
.report-card p { display: -webkit-box; overflow: hidden; margin: 0; color: var(--ink-soft); -webkit-box-orient: vertical; -webkit-line-clamp: 4; font: 17px/1.85 var(--font-reading); }
.report-card footer { align-self: end; padding-top: 12px; border-top: 1px solid var(--line); }
.report-card footer strong { color: var(--blue); }
</style>
