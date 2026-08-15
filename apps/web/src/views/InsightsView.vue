<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

import DataLoadErrorNotice from '@/components/data/DataLoadErrorNotice.vue'
import DataLoadingNotice from '@/components/data/DataLoadingNotice.vue'
import DataScopeNotice from '@/components/data/DataScopeNotice.vue'
import ReadingGuide from '@/components/presentation/ReadingGuide.vue'
import {
  loadMacroReportIndex,
  loadMatrixIndex,
  loadOverview,
  loadPresentation,
  loadPresentationCoverage,
  loadSignalIndex,
  type MacroReportIndexPayload,
  type MatrixIndexPayload,
  type OverviewPayload,
  type PresentationCoveragePayload,
  type PresentationPayload,
  type SignalIndexPayload,
} from '@/data/serving'
import { labelDimension } from '@/taxonomy/labels'

const overview = ref<OverviewPayload>()
const presentation = ref<PresentationPayload>()
const coverage = ref<PresentationCoveragePayload>()
const signals = ref<SignalIndexPayload>()
const matrices = ref<MatrixIndexPayload>()
const reports = ref<MacroReportIndexPayload>()
const loadError = ref('')

const ready = computed(() =>
  Boolean(
    overview.value &&
      presentation.value &&
      coverage.value &&
      signals.value &&
      matrices.value &&
      reports.value,
  ),
)

async function loadPageData(): Promise<void> {
  loadError.value = ''
  try {
    const values = await Promise.all([
      loadOverview(),
      loadPresentation(),
      loadPresentationCoverage(),
      loadSignalIndex(),
      loadMatrixIndex(),
      loadMacroReportIndex(),
    ])
    ;[overview.value, presentation.value, coverage.value, signals.value, matrices.value, reports.value] =
      values
  } catch (error) {
    loadError.value = error instanceof Error ? error.message : '无法读取生态洞察目录。'
  }
}

onMounted(loadPageData)

const leadingDimensions = computed(() =>
  Object.entries(signals.value?.dimension_counts ?? {})
    .sort((left, right) => right[1] - left[1])
    .slice(0, 4),
)
</script>

<template>
  <div class="page insights-home">
    <header class="page-header">
      <div>
        <p class="eyebrow">Ecosystem insights</p>
        <h1 class="page-title">先知道有哪些成果，再选择要深入的问题。</h1>
        <p class="page-lede">
          趋势回答“什么在变化”，关系图谱回答“什么共同出现”，报告把经过验证的数字组织成可阅读结论。
        </p>
      </div>
    </header>

    <DataLoadErrorNotice v-if="loadError" :message="loadError" @retry="loadPageData" />
    <DataLoadingNotice v-else-if="!ready" message="正在核对洞察模块与成果覆盖…" />

    <template v-else>
      <DataScopeNotice v-if="overview" :meta="overview.meta" />
      <ReadingGuide :levels="presentation?.reading_levels ?? []" />

      <section class="insight-route-grid" aria-label="生态洞察模块">
        <RouterLink class="insight-route panel insight-route--blue" to="/insights/trends">
          <span class="insight-route__number">{{ signals?.total }}</span>
          <div>
            <p class="eyebrow">趋势</p>
            <h2>哪些构成正在变化？</h2>
            <p>完整保留全部研究信号，先看证据等级和两期变化，再进入指标口径与代表项目。</p>
            <small>
              {{ leadingDimensions.map(([dimension, count]) => `${labelDimension(dimension)} ${count}`).join(' · ') }}
            </small>
          </div>
        </RouterLink>

        <RouterLink class="insight-route panel insight-route--gold" to="/insights/landscape">
          <span class="insight-route__number">{{ matrices?.total }}</span>
          <div>
            <p class="eyebrow">关系图谱</p>
            <h2>哪些用户、任务与技术共同出现？</h2>
            <p>从问题导向的矩阵进入全部单元格、关联结构汇总和真实项目，不把共现误写成因果。</p>
            <small>{{ coverage?.entries.find((item) => item.result_type === 'association_rules')?.total }} 条关联规则</small>
          </div>
        </RouterLink>

        <RouterLink class="insight-route panel insight-route--ink" to="/insights/reports">
          <span class="insight-route__number">{{ reports?.total }}</span>
          <div>
            <p class="eyebrow">研究报告</p>
            <h2>经过验证的数字意味着什么？</h2>
            <p>阅读周报、月报与趋势报告；每条结论保留证据等级、替代解释、限制和类型化引用。</p>
            <small>确定性校验通过后才进入报告中心</small>
          </div>
        </RouterLink>
      </section>

      <section class="coverage-note panel">
        <div>
          <p class="eyebrow">Result coverage</p>
          <h2>{{ coverage?.complete ? '当前正式成果均有可到达入口。' : '部分成果尚未形成可到达入口。' }}</h2>
          <p>页面默认只展示最重要的信息；完整对象通过详情、分页和研究目录保留。</p>
        </div>
        <RouterLink class="button" to="/data">查看成果覆盖清单</RouterLink>
      </section>
    </template>
  </div>
</template>

<style scoped>
.insight-route-grid { display: grid; gap: 16px; }
.insight-route {
  display: grid;
  min-height: 260px;
  grid-template-columns: minmax(120px, 0.25fr) minmax(0, 1fr);
  gap: clamp(24px, 5vw, 72px);
  align-items: center;
  padding: clamp(26px, 5vw, 58px);
  border-top: 3px solid var(--blue);
}
.insight-route--gold { border-top-color: var(--gold); }
.insight-route--ink { border-top-color: var(--ink); }
.insight-route__number { font-family: var(--font-mono); font-size: clamp(54px, 8vw, 106px); letter-spacing: -0.08em; }
.insight-route h2 { margin-bottom: 12px; font-size: clamp(28px, 4vw, 46px); }
.insight-route p:not(.eyebrow) { max-width: 760px; color: var(--ink-soft); }
.insight-route small { color: var(--ink-faint); }
.coverage-note { display: flex; gap: 24px; align-items: center; justify-content: space-between; padding: 28px; }
.coverage-note h2 { margin-bottom: 6px; }
.coverage-note p:last-child { margin: 0; color: var(--ink-soft); }
@media (max-width: 680px) {
  .insight-route { min-height: 0; grid-template-columns: 1fr; gap: 12px; }
  .coverage-note { align-items: flex-start; flex-direction: column; }
}
</style>
