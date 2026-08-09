<script setup lang="ts">
import '@/charts/echarts'

import { computed, ref } from 'vue'
import VChart from 'vue-echarts'

import { researchChartOption } from '@/charts/research-chart'
import MethodologyDrawer from '@/components/data/MethodologyDrawer.vue'
import { downloadCsv, type CsvRow, type CsvValue } from '@/data/csv'
import type { ResearchChartDataset, ResearchChartSpec } from '@/data/serving'

const props = defineProps<{
  spec: ResearchChartSpec
  dataset: ResearchChartDataset
}>()

const tableVisible = ref(false)
const selectedProjectIds = ref<string[]>([])
const option = computed(() => researchChartOption(props.spec, props.dataset))
const initOptions = computed(() => ({ renderer: props.spec.renderer }))

function downloadData(): void {
  const rows: CsvRow[] = props.dataset.rows.map((row) =>
    Object.fromEntries(
      Object.entries(row).map(([key, value]) => [
        key,
        (typeof value === 'object' && value !== null ? JSON.stringify(value) : value) as CsvValue,
      ]),
    ),
  )
  downloadCsv(
    `${props.spec.chart_id}.csv`,
    props.dataset.columns.map((key) => ({ key, label: key })),
    rows,
  )
}

function showProjectDrilldown(event: { data?: unknown }): void {
  if (!props.spec.drilldown) return
  const rawRow = Array.isArray(event.data) ? event.data.at(-1) : event.data
  if (!rawRow || typeof rawRow !== 'object' || !("project_ids" in rawRow)) return
  const projectIds = (rawRow as { project_ids?: unknown }).project_ids
  selectedProjectIds.value = Array.isArray(projectIds)
    ? projectIds.filter((value): value is string => typeof value === 'string').slice(0, 12)
    : []
}
</script>

<template>
  <section class="analytics-chart panel">
    <header>
      <p class="eyebrow">{{ spec.question }}</p>
      <h3>{{ spec.title }}</h3>
      <p>{{ spec.subtitle }}</p>
    </header>
    <VChart
      class="analytics-chart__canvas"
      :option="option"
      :init-options="initOptions"
      autoresize
      @click="showProjectDrilldown"
    />
    <aside v-if="selectedProjectIds.length" class="analytics-chart__drilldown" aria-live="polite">
      <strong>对应项目</strong>
      <RouterLink
        v-for="(projectId, index) in selectedProjectIds"
        :key="projectId"
        :to="`/projects/${projectId}`"
      >
        项目 {{ index + 1 }}
      </RouterLink>
    </aside>
    <footer>
      <MethodologyDrawer
        :analytics-run-id="spec.analytics_run_id"
        :metric-ids="spec.metric_ids"
        :methodology="spec.methodology"
        :denominator-description="spec.denominator_description"
        :time-basis="spec.time_basis"
        :taxonomy-versions="spec.provenance.taxonomy_versions"
        :limitations="spec.limitations"
      />
      <div>
        <button type="button" @click="tableVisible = !tableVisible">
          {{ tableVisible ? '收起数据' : '查看数据' }}
        </button>
        <button type="button" @click="downloadData">下载 CSV</button>
      </div>
    </footer>
    <div v-if="tableVisible" class="analytics-chart__table">
      <table>
        <caption class="sr-only">{{ spec.title }}数据表</caption>
        <thead><tr><th v-for="column in dataset.columns" :key="column">{{ column }}</th></tr></thead>
        <tbody>
          <tr v-for="(row, index) in dataset.rows" :key="index">
            <td v-for="column in dataset.columns" :key="column">{{ row[column] ?? '—' }}</td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>
</template>

<style scoped>
.analytics-chart { min-width: 0; overflow: hidden; }
.analytics-chart > header { padding: 20px 22px 0; }
.analytics-chart h3 { margin: 3px 0 5px; font-size: 21px; }
.analytics-chart header > p:last-child { color: var(--ink-faint); font-size: 12px; }
.analytics-chart__canvas { width: 100%; height: 440px; }
.analytics-chart__drilldown {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 14px;
  align-items: center;
  padding: 10px 20px;
  border-top: 1px solid var(--line);
  font-size: 11px;
}
.analytics-chart__drilldown a { color: var(--blue); font-weight: 700; }
.analytics-chart > footer {
  display: flex;
  gap: 18px;
  align-items: flex-start;
  justify-content: space-between;
  padding: 12px 20px;
  border-top: 1px solid var(--line);
  font-size: 11px;
}
.analytics-chart footer > div:last-child { display: flex; gap: 14px; }
.analytics-chart button { padding: 0; color: var(--blue); background: transparent; cursor: pointer; font-size: 11px; font-weight: 700; }
.analytics-chart__table { max-height: 320px; overflow: auto; border-top: 1px solid var(--line); }
.analytics-chart table { width: 100%; border-collapse: collapse; }
.analytics-chart th, .analytics-chart td { padding: 8px 12px; border-bottom: 1px solid var(--line); text-align: left; font-size: 10px; }
.analytics-chart th { position: sticky; top: 0; background: var(--surface); }
@media (max-width: 680px) {
  .analytics-chart__canvas { height: 360px; }
  .analytics-chart > footer { flex-direction: column; }
}
</style>
