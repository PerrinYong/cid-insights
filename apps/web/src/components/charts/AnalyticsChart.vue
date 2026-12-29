<script setup lang="ts">
import { computed, nextTick, ref } from 'vue'
import { useChartRenderer } from '@/charts/use-chart-renderer'
import { english as en } from '@/locale'
import { activityLabel, activityValue } from '@/english/activity'

import { chartCellText, chartColumnLabel, chartDisplayText, chartReadingGuide, chartSourceRowIndex } from '@/content/chart-reading'
import { chartFamilyName, chartTopic, timeBasisText } from '@/content/metric-labels'
import { researchChartOption } from '@/charts/research-chart'
import MethodologyDrawer from '@/components/data/MethodologyDrawer.vue'
import { downloadCsv, type CsvRow, type CsvValue } from '@/data/csv'
import {
  loadAnalyticsDrilldown,
  loadProjectNames,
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

const { plot, renderer, failed, reloadPage } = useChartRenderer()
const tableVisible = ref(false)
const topic = computed(() => en
  ? { title: 'Weekly listings', question: 'Projects added each week and how many have been analyzed' }
  : chartTopic(props.dataset.dataset_id))
const timeBasis = computed(() => en ? 'Monday to Sunday, Beijing time' : timeBasisText(props.spec.time_basis))
const projectNames = ref<ReadonlyMap<string, string>>(new Map())
let drilldownRequest = 0
const columns = computed(() => props.dataset.columns.filter(key => !['comparison_id', 'ci_span', 'project_ids'].includes(key)))
const first = computed(() => props.dataset.rows[0])
const selectedProjectIds = ref<string[]>([])
const drilldownLoading = ref(false)
const drilldownFailed = ref(false)
const drilldown = ref<HTMLElement>()
const selectedRow = ref(-1)
const option = computed(() => researchChartOption(props.spec, props.dataset, en))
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
    // Keep machine-readable CSV identifiers and original numeric values stable.
    props.dataset.columns.map((key) => ({ key, label: key })),
    rows,
  )
}

async function openTableRow(row: Record<string, unknown>) {
  void showProjectDrilldown({ data: row })
  await nextTick()
  drilldown.value?.focus()
}

async function showProjectDrilldown(event: { data?: unknown }): Promise<void> {
  const rowIndex = chartSourceRowIndex(props.dataset.rows, event.data)
  if (!props.spec.drilldown || rowIndex < 0) return
  const request = ++drilldownRequest
  selectedProjectIds.value = []
  selectedRow.value = rowIndex
  drilldownFailed.value = false
  drilldownLoading.value = true
  try {
    const payload = await loadAnalyticsDrilldown(
      props.dataset.dataset_id,
      rowIndex,
      props.drilldownShardSize,
    )
    if (request !== drilldownRequest) return
    const row = payload.rows.find((item) => item.row_index === rowIndex)
    const ids = row?.project_ids.slice(0, 12) ?? []
    const names = await loadProjectNames(ids)
    if (request !== drilldownRequest) return
    projectNames.value = names
    selectedProjectIds.value = ids
  } catch {
    if (request === drilldownRequest) drilldownFailed.value = true
  } finally {
    if (request === drilldownRequest) drilldownLoading.value = false
  }
}
</script>

<template>
  <section class="analytics-chart panel">
    <header>
      <p class="eyebrow"><template v-if="!en">{{ chartFamilyName(spec.family) }} · </template>{{ topic.title }}</p>
      <h3>{{ topic.question }}</h3>
      <p v-if="spec.family === 'bar' && first">共 {{ chartCellText('denominator', first.denominator, dataset.dataset_id) }} 个已分析项目，其中 {{ chartCellText('unknown_count', first.unknown_count, dataset.dataset_id) }} 个缺少这项信息。</p>
      <p v-else-if="en">{{ timeBasis }}. Incomplete weeks are excluded from formal comparisons.</p>
      <p v-else-if="spec.family === 'trend'">{{ timeBasis }}。尚未结束的周期不参与正式比较。</p>
      <p v-else>{{ chartDisplayText(spec.subtitle) }}</p>
      <p v-if="dataset.dataset_id.includes('pricing_model')">收费方式保留资料中的不同表述，含义相近的条目可能分别列出。</p>
    </header>
    <p v-if="en" class="analytics-chart__reading"><strong>How to read this</strong>Projects are grouped by first listing date. Spikes can reflect bulk additions. The lines overlap when every project listed that week has been analyzed.</p>
    <p v-else class="analytics-chart__reading"><strong>怎么看</strong>{{ chartReadingGuide(spec) }}</p>
    <p v-if="spec.family === 'trend' && spec.variant !== 'source_activity'" class="chart-hint">图中最多显示 8 类。点选图例可隐藏或恢复一条线。</p>
    <div ref="plot" class="analytics-chart__canvas">
      <component
        :is="renderer"
        v-if="renderer"
        :option="option"
        :init-options="initOptions"
        autoresize
        @click="showProjectDrilldown"
      />
      <div v-else-if="failed" class="chart-error">
        <p role="status">{{ en ? 'Chart unavailable. You can still view the data or download the CSV below.' : '图表加载失败。你仍可在下方查看数据或下载 CSV。' }}</p>
        <button type="button" @click="reloadPage">{{ en ? 'Reload page' : '重新加载页面' }}</button>
      </div>
      <span v-else>{{ en ? 'Loading chart…' : '正在加载图表…' }}</span>
    </div>
    <div v-if="fullRowCount > dataset.rows.length" class="analytics-chart__scope">
      {{ en ? 'Rows shown' : '图形为保证可读性展示' }} {{ dataset.rows.length }} / {{ fullRowCount }} {{ en ? '' : '行；' }}
      <RouterLink :to="`/analytics/research/chart-datasets/${dataset.dataset_id}`">
        {{ en ? 'View all data' : '查看完整数据集' }} →
      </RouterLink>
    </div>
    <aside v-if="selectedRow >= 0" ref="drilldown" tabindex="-1" :aria-label="en ? 'Projects' : '对应项目'" class="analytics-chart__drilldown" aria-live="polite">
      <span v-if="drilldownLoading">{{ en ? 'Loading projects…' : '正在读取对应项目…' }}</span>
      <button v-else-if="drilldownFailed" type="button" @click="showProjectDrilldown({ data: dataset.rows[selectedRow] })">
        {{ en ? 'Could not load projects. Retry' : '项目加载失败，点击重试' }}
      </button>
      <strong v-else-if="selectedProjectIds.length">{{ en ? 'Example projects' : '对应项目' }}</strong>
      <span v-else>{{ en ? 'No linked projects.' : '这项数据没有关联项目。' }}</span>
      <RouterLink
        v-for="(projectId, index) in selectedProjectIds"
        :key="projectId"
        :to="`/projects/${projectId}`"
      >
        {{ projectNames.get(projectId) ?? (en ? 'Project ' : '项目 ') + (index + 1) }}
      </RouterLink>
    </aside>
    <footer>
      <MethodologyDrawer
        :denominator-description="en ? 'All distinct projects first listed in each week.' : spec.denominator_description.replace('通过当前质量门禁的项目级 Insight', '已完成分析并通过审核的项目').replace('通过质量门禁项目', '已审核项目')"
        :time-basis="timeBasis"
        :limitations="en ? ['Listing dates may differ from launch dates. Counts do not measure user growth.'] : spec.limitations"
      />
      <div>
        <button type="button" :aria-expanded="tableVisible" @click="tableVisible = !tableVisible">
          {{ en ? (tableVisible ? 'Hide data' : 'View data') : (tableVisible ? '收起数据' : '查看数据') }}
        </button>
        <button type="button" @click="downloadData">{{ en ? 'Download CSV' : '下载 CSV' }}</button>
      </div>
    </footer>
    <div v-if="tableVisible" class="analytics-chart__table" role="region" :aria-label="topic.title + (en ? ' data' : '数据表')" tabindex="0">
      <table>
        <caption class="sr-only">{{ topic.title }}{{ en ? ' data' : '数据表' }}</caption>
        <thead><tr><th v-if="spec.drilldown">{{ en ? 'Projects' : '对应项目' }}</th><th v-for="column in columns" :key="column">{{ en ? activityLabel(column) : chartColumnLabel(column, dataset.dataset_id) }}</th></tr></thead>
        <tbody>
          <tr v-for="(row, index) in dataset.rows" :key="index">
            <td v-if="spec.drilldown">
              <button
                type="button"
                :aria-label="en ? 'View projects for ' + row.period : `查看第 ${index + 1} 行对应项目`"
                :aria-pressed="selectedRow === index"
                @click="openTableRow(row)"
              >{{ en ? 'View projects' : '查看项目' }}</button>
            </td>
            <td v-for="column in columns" :key="column">{{ en ? activityValue(column, row[column]) : chartCellText(column, row[column], dataset.dataset_id) }}</td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>
</template>

<style scoped>
.chart-error { text-align: center; padding: 16px; color: var(--ink-soft); }
.analytics-chart { min-width: 0; max-width: 100%; overflow: hidden; scroll-margin-top: 144px; }
.analytics-chart > header { padding: 20px 22px 0; }
:global(.en-edition .analytics-chart > header) { margin: 0; max-width: none; }
:global(.en-edition .analytics-chart p) { max-width: none; }
.analytics-chart h3 { margin: 3px 0 5px; font-size: 21px; }
.analytics-chart header > p:last-child { color: var(--ink-faint); font-size: 13px; }
.analytics-chart__canvas { display: grid; grid-template: 100% / 100%; place-items: center; color: var(--ink-soft); font-size: 14px; width: 100%; height: 430px; }
.analytics-chart__reading { margin: 16px 22px 0; padding: 12px 14px; border-radius: 8px; color: var(--ink-soft); background: var(--blue-soft); font-size: 14px; }
.chart-hint { margin: 10px 22px; color: var(--ink-soft); font-size: 13px; }
.analytics-chart__reading strong { margin-right: 10px; color: var(--ink); }
.analytics-chart__drilldown {
  scroll-margin-top: 144px;
  display: flex;
  flex-wrap: wrap;
  gap: 8px 14px;
  align-items: center;
  padding: 10px 20px;
  border-top: 1px solid var(--line);
  font-size: 13px;
}
.analytics-chart__drilldown a { color: var(--blue); font-weight: 700; }
.analytics-chart__scope { padding: 10px 20px; border-top: 1px solid var(--line); color: var(--ink-faint); font-size: 13px; }
.analytics-chart__scope a { color: var(--blue); font-weight: 700; }
.analytics-chart > footer {
  display: flex;
  gap: 18px;
  align-items: flex-start;
  justify-content: space-between;
  padding: 12px 20px;
  border-top: 1px solid var(--line);
  font-size: 13px;
}
.analytics-chart footer > div:last-child { display: flex; gap: 14px; }
.analytics-chart button { min-height: 44px; padding: 6px 8px; color: var(--blue); background: transparent; cursor: pointer; font-size: 13px; font-weight: 700; }
.analytics-chart__table button[aria-pressed="true"] { background: var(--blue-soft); }
.analytics-chart__table { max-height: 320px; overflow: auto; border-top: 1px solid var(--line); }
.analytics-chart table { width: 100%; border-collapse: collapse; }
.analytics-chart th, .analytics-chart td { padding: 8px 12px; border-bottom: 1px solid var(--line); text-align: left; font-size: 13px; }
.analytics-chart td, .analytics-chart th { white-space: nowrap; font-variant-numeric: tabular-nums; }
.analytics-chart th { position: sticky; top: 0; background: var(--surface); }
@media (max-width: 680px) {
  .analytics-chart__canvas { height: 360px; }
  .analytics-chart > footer { flex-direction: column; }
}
</style>
