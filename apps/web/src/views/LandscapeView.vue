<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

import DeferredAnalyticsChart from '@/components/charts/DeferredAnalyticsChart.vue'
import DataLoadErrorNotice from '@/components/data/DataLoadErrorNotice.vue'
import DataLoadingNotice from '@/components/data/DataLoadingNotice.vue'
import DataScopeNotice from '@/components/data/DataScopeNotice.vue'
import MeaningBoundary from '@/components/data/MeaningBoundary.vue'
import Breadcrumbs from '@/components/layout/Breadcrumbs.vue'
import SectionNav from '@/components/layout/SectionNav.vue'
import {
  loadLandscapeAnalytics,
  loadAssociationIndex,
  loadMatrixIndex,
  loadOverview,
  type AssociationIndexPayload,
  type AnalyticsPayload,
  type CrossTabCell,
  type OverviewPayload,
  type MatrixIndexPayload,
} from '@/data/serving'
import { labelDimension, labelDimensionValue } from '@/taxonomy/labels'

const overview = ref<OverviewPayload>()
const analytics = ref<AnalyticsPayload>()
const matrixIndex = ref<MatrixIndexPayload>()
const associationIndex = ref<AssociationIndexPayload>()
const loadError = ref('')
const dataReady = computed(() =>
  Boolean(overview.value && analytics.value && matrixIndex.value && associationIndex.value),
)

async function loadPageData(): Promise<void> {
  loadError.value = ''
  overview.value = undefined
  analytics.value = undefined
  matrixIndex.value = undefined
  associationIndex.value = undefined
  void loadOverview()
    .then((payload) => { overview.value = payload })
    .catch((error: unknown) => {
      loadError.value = error instanceof Error ? error.message : '无法读取图谱摘要。'
    })
  void loadLandscapeAnalytics()
    .then((payload) => { analytics.value = payload })
    .catch((error: unknown) => {
      loadError.value = error instanceof Error ? error.message : '无法读取图谱数据。'
    })
  void loadMatrixIndex()
    .then((payload) => { matrixIndex.value = payload })
    .catch((error: unknown) => {
      loadError.value = error instanceof Error ? error.message : '无法读取完整矩阵目录。'
    })
  void loadAssociationIndex()
    .then((payload) => { associationIndex.value = payload })
    .catch((error: unknown) => {
      loadError.value = error instanceof Error ? error.message : '无法读取关联规则目录。'
    })
}

onMounted(loadPageData)

const userTaskMatrix = computed(() =>
  analytics.value?.matrices.find(
    (matrix) => matrix.matrix_id === 'target_user__primary_jtbd',
  ),
)
const eligibleCells = computed(
  () => userTaskMatrix.value?.cells.filter((cell) => cell.eligible_for_insight) ?? [],
)
const xValues = computed(() => [...new Set(eligibleCells.value.map((cell) => cell.x_value))])
const yValues = computed(() => [...new Set(eligibleCells.value.map((cell) => cell.y_value))])
const maximumCount = computed(() =>
  Math.max(1, ...eligibleCells.value.map((cell) => cell.count)),
)
const researchMatrixChartIds = [
  'chart-matrix-human_need__technical_domain',
  'chart-matrix-technical_domain__technical_layer',
  'chart-matrix-primary_domain__product_form',
]

function matrixCell(xValue: string, yValue: string): CrossTabCell | undefined {
  return eligibleCells.value.find(
    (cell) => cell.x_value === xValue && cell.y_value === yValue,
  )
}
</script>

<template>
  <div class="page">
    <SectionNav section="analytics" />
    <Breadcrumbs current="关系图谱" />
    <header class="page-header">
      <div>
        <p class="eyebrow">Landscape</p>
        <h1 class="page-title">关系图谱</h1>
        <p class="page-lede">
          图谱只使用通过质量审查的用户、任务、能力和产品形态标签，不从项目名称猜测关系。
        </p>
      </div>
    </header>

    <DataLoadErrorNotice
      v-if="loadError"
      :message="loadError"
      @retry="loadPageData"
    />
    <DataLoadingNotice v-else-if="!dataReady" message="正在读取图谱与样本门槛…" />
    <DataScopeNotice v-else-if="overview" :meta="overview.meta" />
    <MeaningBoundary v-if="overview" />

    <section v-if="dataReady && !eligibleCells.length" class="landscape-empty panel">
      <span class="landscape-empty__index">MATRIX / PENDING</span>
      <div>
        <p class="eyebrow">Sample guardrail</p>
        <h2>用户 × Job To Be Done 图谱尚未达到发布门槛。</h2>
        <p>
          当前仅有 {{ overview?.meta.analyzed_sample_size ?? 0 }} 个项目具备审核后的语义标签。
          当前计算得到 {{ userTaskMatrix?.suppressed_cell_count ?? 0 }} 个低样本单元格，
          均被确定性门槛抑制。
        </p>
        <RouterLink class="button" :to="{ path: '/projects', query: { analysis: 'approved' } }">查看已分析项目</RouterLink>
      </div>
    </section>

    <section v-if="dataReady" class="research-matrices">
      <div class="section-heading">
        <div>
          <p class="eyebrow">Business × Technology</p>
          <h2>从人类需要下钻到技术范畴与实现层级</h2>
        </div>
        <p>单元格包含 count、行列分母、support 与 lift；关联不解释为因果。</p>
      </div>
      <DeferredAnalyticsChart
        v-for="chartId in researchMatrixChartIds"
        :key="chartId"
        :chart-id="chartId"
      />
    </section>

    <section v-if="dataReady && eligibleCells.length" class="matrix-panel panel">
      <header>
        <div>
          <p class="eyebrow">User × Job To Be Done</p>
          <h2>用户任务聚集</h2>
          <p>哪些目标用户与任务经常在同一批项目中共同出现？</p>
        </div>
        <p>
          仅展示 n≥{{ analytics?.guardrails.minimum_projects_per_cell }} 的单元格；
          数字是项目数，深色表示同一用户下占比更高。
        </p>
      </header>
      <div class="matrix-scroll">
        <table>
          <thead>
            <tr>
              <th scope="col">用户 / 任务</th>
              <th v-for="xValue in xValues" :key="xValue" scope="col">
                {{ labelDimensionValue('target_user', xValue) }}
              </th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="yValue in yValues" :key="yValue">
              <th scope="row">{{ labelDimensionValue('primary_jtbd', yValue) }}</th>
              <td v-for="xValue in xValues" :key="xValue">
                <RouterLink
                  v-if="matrixCell(xValue, yValue)"
                  :to="{
                    path: '/projects',
                    query: { user: xValue, jtbd: yValue, analysis: 'approved' },
                  }"
                  :style="{
                    backgroundColor: `rgba(35, 89, 196, ${
                      0.12 + 0.72 * (matrixCell(xValue, yValue)!.count / maximumCount)
                    })`,
                  }"
                  :aria-label="`${labelDimensionValue('target_user', xValue)}与${labelDimensionValue('primary_jtbd', yValue)}：${matrixCell(xValue, yValue)!.count} 个项目`"
                >
                  {{ matrixCell(xValue, yValue)!.count }}
                </RouterLink>
                <span v-else>—</span>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <footer>
        已展示 {{ userTaskMatrix?.eligible_cell_count }} 个单元格 ·
        抑制 {{ userTaskMatrix?.suppressed_cell_count }} 个低样本单元格
      </footer>
    </section>

    <section v-if="dataReady" class="complete-landscape">
      <div class="section-heading">
        <div>
          <p class="eyebrow">Complete relationship catalog</p>
          <h2>全部 {{ matrixIndex?.total }} 个关系矩阵</h2>
          <p>摘要用于快速选择问题；每个矩阵的全部单元格通过分页详情保留。</p>
        </div>
        <RouterLink class="button" to="/analytics/relationships/associations">
          查看 {{ associationIndex?.total }} 条规则的结构汇总
        </RouterLink>
      </div>
      <div class="matrix-catalog">
        <RouterLink
          v-for="matrix in matrixIndex?.matrices"
          :key="matrix.matrix_id"
          class="matrix-card panel"
          :to="`/analytics/relationships/${matrix.matrix_id}`"
        >
          <span>{{ matrix.cell_count }} 个单元格</span>
          <h3>{{ labelDimension(matrix.x_dimension) }} × {{ labelDimension(matrix.y_dimension) }}</h3>
          <p>在当前 {{ matrix.sample_size }} 个项目样本中，这两个维度如何共同出现？</p>
          <small>查看完整矩阵与项目下钻 →</small>
        </RouterLink>
      </div>
    </section>
  </div>
</template>

<style scoped>
.landscape-empty {
  display: grid;
  min-height: 480px;
  grid-template-columns: 0.7fr 1.3fr;
  gap: 50px;
  align-items: center;
  padding: clamp(30px, 6vw, 72px);
  border-top: 3px solid var(--gold);
}

.landscape-empty__index {
  color: var(--line-strong);
  font-family: var(--font-mono);
  font-size: clamp(28px, 5vw, 68px);
}

.landscape-empty h2 {
  margin-bottom: 14px;
  font-size: clamp(28px, 4vw, 46px);
}

.landscape-empty p {
  color: var(--ink-soft);
}

.research-matrices {
  display: grid;
  gap: 18px;
}

.matrix-panel {
  overflow: hidden;
}

.matrix-panel > header {
  display: flex;
  gap: 30px;
  align-items: end;
  justify-content: space-between;
  padding: 24px;
}

.matrix-panel > header h2 {
  font-size: 28px;
}

.matrix-panel > header > p {
  max-width: 460px;
  margin: 0;
  color: var(--ink-soft);
  font-size: 13px;
}

.matrix-scroll {
  overflow-x: auto;
}

.matrix-panel table {
  width: 100%;
  min-width: 760px;
  border-collapse: collapse;
}

.matrix-panel th,
.matrix-panel td {
  min-width: 104px;
  padding: 8px;
  border: 1px solid var(--line);
  text-align: center;
  font-size: 12px;
}

.matrix-panel tbody th {
  min-width: 180px;
  text-align: left;
}

.matrix-panel td a,
.matrix-panel td span {
  display: grid;
  min-height: 46px;
  place-items: center;
  color: var(--ink);
  font-family: var(--font-mono);
}

.matrix-panel td a {
  border-radius: 4px;
  text-decoration: none;
}

.matrix-panel > footer {
  padding: 12px 24px;
  color: var(--ink-faint);
  font-size: 11px;
}

.complete-landscape { display: grid; gap: 16px; }
.matrix-catalog { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 14px; }
.matrix-card { display: grid; min-height: 190px; align-content: space-between; padding: 20px; }
.matrix-card > span, .matrix-card small { color: var(--blue); font-family: var(--font-mono); font-size: 11px; }
.matrix-card h3 { margin: 18px 0 8px; font-size: 20px; }
.matrix-card p { color: var(--ink-soft); font-size: 13px; }

@media (max-width: 720px) {
  .landscape-empty {
    grid-template-columns: 1fr;
    gap: 18px;
  }

  .matrix-catalog { grid-template-columns: 1fr; }

  .matrix-panel > header {
    display: grid;
  }
}
</style>
