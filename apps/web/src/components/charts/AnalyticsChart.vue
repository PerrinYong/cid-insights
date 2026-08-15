<script setup lang="ts">
import '@/charts/echarts'

import { computed, ref } from 'vue'
import VChart from 'vue-echarts'

import { researchChartOption } from '@/charts/research-chart'
import MethodologyDrawer from '@/components/data/MethodologyDrawer.vue'
import { downloadCsv, type CsvRow, type CsvValue } from '@/data/csv'
import {
  loadAnalyticsDrilldown,
  type ResearchChartDataset,
  type ResearchChartSpec,
} from '@/data/serving'

const props = defineProps<{
  spec: ResearchChartSpec
  dataset: ResearchChartDataset
  drilldownShardSize: number
  fullRowCount: number
  dataPageCount: number
}>()

const tableVisible = ref(false)
const selectedProjectIds = ref<string[]>([])
const drilldownError = ref('')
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

async function showProjectDrilldown(event: { dataIndex?: number }): Promise<void> {
  if (!props.spec.drilldown || event.dataIndex == null) return
  drilldownError.value = ''
  try {
    const payload = await loadAnalyticsDrilldown(
      props.dataset.dataset_id,
      event.dataIndex,
      props.drilldownShardSize,
    )
    const row = payload.rows.find((item) => item.row_index === event.dataIndex)
    selectedProjectIds.value = row?.project_ids.slice(0, 12) ?? []
  } catch (error) {
    drilldownError.value = error instanceof Error ? error.message : '项目下钻暂时不可用。'
  }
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
    <div v-if="fullRowCount > dataset.rows.length" class="analytics-chart__scope">
      图形为保证可读性展示 {{ dataset.rows.length }} / {{ fullRowCount }} 行；
      <RouterLink :to="`/data/research/chart-datasets/${dataset.dataset_id}`">
        查看完整数据集 →
      </RouterLink>
    </div>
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
    <p v-else-if="drilldownError" class="analytics-chart__drilldown-error" role="status">
      {{ drilldownError }}
    </p>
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
.analytics-chart__drilldown-error { margin: 0; padding: 10px 20px; color: var(--ink-soft); font-size: 11px; }
.analytics-chart__scope { padding: 10px 20px; border-top: 1px solid var(--line); color: var(--ink-faint); font-size: 11px; }
.analytics-chart__scope a { color: var(--blue); font-weight: 700; }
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
