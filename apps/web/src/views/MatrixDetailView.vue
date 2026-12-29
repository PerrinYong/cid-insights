<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useDetailHead } from '@/seo/head'
import { matrixPage } from '@/seo/pages'

import DataLoadErrorNotice from '@/components/data/DataLoadErrorNotice.vue'
import DataLoadingNotice from '@/components/data/DataLoadingNotice.vue'
import SectionNav from '@/components/layout/SectionNav.vue'
import RelatedProjects from '@/components/projects/RelatedProjects.vue'
import ResearchProjectsLink from '@/components/projects/ResearchProjectsLink.vue'
import { proportion } from '@/projects/research-links'
import ResearchDetails from '@/components/presentation/ResearchDetails.vue'
import {
  loadMatrixIndex,
  loadMatrixPage,
  type MatrixIndexItem,
  type ResearchResultPage,
} from '@/data/serving'
import { topicName } from '@/content/metric-labels'
import { labelDimensionValue } from '@/taxonomy/labels'

const route = useRoute()
const matrix = ref<MatrixIndexItem>()
const resultPage = ref<ResearchResultPage>()
const page = ref(Number(history.state?.matrixPage) || 1)
watch(page, n => history.replaceState({ ...history.state, matrixPage: n }, ''))
const loadError = ref('')

async function loadMatrix(): Promise<void> {
  loadError.value = ''
  resultPage.value = undefined
  try {
    const matrixId = String(route.params.matrixId)
    const index = await loadMatrixIndex()
    matrix.value = index.matrices.find((item) => item.matrix_id === matrixId)
    if (!matrix.value) throw new Error('未找到这个关系矩阵。')
    resultPage.value = await loadMatrixPage(matrixId, page.value)
  } catch (error) {
    loadError.value = error instanceof Error ? error.message : '无法读取关系矩阵。'
  }
}

watch([() => route.params.matrixId, page], loadMatrix, { immediate: true })

const sortedCells = computed(() =>
  [...(resultPage.value?.items ?? [])].sort(
    (left, right) => Number(right.count ?? 0) - Number(left.count ?? 0),
  ),
)

function text(item: Record<string, unknown>, key: string): string {
  return typeof item[key] === 'string' ? String(item[key]) : 'unknown'
}

function number(item: Record<string, unknown>, key: string): number {
  return typeof item[key] === 'number' ? Number(item[key]) : 0
}

function projectIds(item: Record<string, unknown>): string[] {
  return Array.isArray(item.project_ids) ? item.project_ids.map(String) : []
}


useDetailHead(
  () => matrix.value?.matrix_id === route.params.matrixId && matrix.value ? matrixPage(matrix.value) : undefined,
  () => loadError.value,
)
</script>

<template>
  <div class="page matrix-detail">
    <SectionNav section="analytics" />
    <DataLoadErrorNotice v-if="loadError" :message="loadError" @retry="loadMatrix" />
    <DataLoadingNotice v-else-if="!matrix || !resultPage" message="正在读取完整矩阵页…" />

    <template v-else>
      <nav class="breadcrumbs" aria-label="面包屑">
        <RouterLink to="/analytics">数据与趋势</RouterLink><span>/</span>
        <RouterLink to="/analytics/relationships">关系图谱</RouterLink><span>/</span><span>矩阵详情</span>
      </nav>
      <header class="page-header">
        <div>
          <p class="eyebrow">Complete matrix</p>
          <h1 class="page-title">{{ topicName(matrix.x_dimension) }} × {{ topicName(matrix.y_dimension) }}</h1>
          <p class="page-lede">在 {{ matrix.sample_size }} 个项目中，共观察到 {{ matrix.cell_count }} 种组合。打开一组项目，看看两类特征如何同时出现。</p>
        </div>
      </header>

      <section class="matrix-explainer panel">
        <div><strong>项目数</strong><span>这个组合实际包含多少项目</span></div>
        <div><strong>两个角度</strong><span>同一批项目，分别与两类项目的总数比较</span></div>
        <div><strong>共现倍数</strong><span>大于 1 表示比独立出现时更常共同出现</span></div>
        <p>共同出现只描述样本关系，不证明一个因素导致另一个因素。</p>
      </section>

      <section class="cell-list">
        <article v-for="cell in sortedCells" :key="`${text(cell, 'x_value')}-${text(cell, 'y_value')}`" class="cell-card panel">
          <header>
            <div>
              <span>{{ topicName(matrix.x_dimension) }}</span>
              <strong>{{ labelDimensionValue(matrix.x_dimension, text(cell, 'x_value')) }}</strong>
            </div>
            <span aria-hidden="true">×</span>
            <div>
              <span>{{ topicName(matrix.y_dimension) }}</span>
              <strong>{{ labelDimensionValue(matrix.y_dimension, text(cell, 'y_value')) }}</strong>
            </div>
          </header>
          <dl>
            <div><dt>项目数</dt><dd>{{ number(cell, 'count') }}</dd></div>
            <div><dt>共现倍数</dt><dd>{{ number(cell, 'lift').toFixed(2) }}</dd></div>
            <div v-if="proportion(cell, 'row')" class="ratio"><dt>在「{{ labelDimensionValue(matrix.x_dimension, text(cell, 'x_value')) }}」中</dt><dd>{{ proportion(cell, 'row') }}</dd></div>
            <div v-if="proportion(cell, 'column')" class="ratio reverse"><dt>在「{{ labelDimensionValue(matrix.y_dimension, text(cell, 'y_value')) }}」中</dt><dd>{{ proportion(cell, 'column') }}</dd></div>
          </dl>
          <ResearchProjectsLink :collection="matrix.matrix_id" :row="cell" />
          <ResearchDetails lazy :title="`查看 ${projectIds(cell).length} 个项目`" summary="项目用于解释这个组合，不代表质量或商业成功">
            <RelatedProjects :ids="projectIds(cell)" />
          </ResearchDetails>
        </article>
      </section>

      <nav class="pagination" aria-label="矩阵分页">
        <button :disabled="page === 1" @click="page -= 1">上一页</button>
        <span>第 {{ resultPage.page }} / {{ resultPage.page_count }} 页</span>
        <button :disabled="page === resultPage.page_count" @click="page += 1">下一页</button>
      </nav>
    </template>
  </div>
</template>

<style scoped>
.breadcrumbs { display: flex; gap: 8px; padding-top: 22px; color: var(--ink-faint); font-size: 12px; }
.breadcrumbs a { color: var(--blue); }
.matrix-explainer { display: grid; grid-template-columns: repeat(3, 1fr); gap: 1px; overflow: hidden; background: var(--line); }
.matrix-explainer > div { display: grid; padding: 18px; background: var(--surface); }
.matrix-explainer span { color: var(--ink-faint); font-size: 12px; }
.matrix-explainer p { grid-column: 1 / -1; margin: 0; padding: 12px 18px; color: var(--gold-strong); background: var(--gold-soft); }
.cell-list { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; }
.cell-card { display: grid; gap: 8px; align-content: start; padding: 18px; min-width: 0; overflow-wrap: anywhere; grid-template-columns: minmax(0, 1fr); }
.cell-card > header { display: grid; grid-template-columns: 1fr auto 1fr; gap: 12px; align-items: center; }
.cell-card > header div { display: grid; }
.cell-card > header div > span { color: var(--ink-faint); font-size: 11px; }
.cell-card > header strong { font-size: 17px; }
.cell-card dl { display: grid; grid-template-columns: 1fr 1fr; margin: 0; border-block: 1px solid var(--line); }
.cell-card dl > div { padding: 7px 0; }
.cell-card dt { color: var(--ink-soft); font-size: 13px; }
.cell-card .ratio { grid-column: 1 / -1; display: flex; flex-wrap: wrap; gap: 4px; justify-content: space-between; align-items: baseline; font-weight: 650; }
.cell-card .reverse { font-weight: 400; color: var(--ink-soft); font-size: 14px; }
.cell-card dd { margin: 2px 0 0; font-family: var(--font-mono); }

.pagination { display: flex; gap: 14px; justify-content: center; align-items: center; }
.pagination button { padding: 8px 13px; border: 1px solid var(--line); border-radius: 999px; background: var(--surface); cursor: pointer; }
.pagination button:disabled { opacity: 0.45; }
.pagination span { color: var(--ink-faint); font-size: 12px; }
@media (max-width: 760px) {
  .matrix-explainer, .cell-list { grid-template-columns: 1fr; }
  .matrix-explainer p { grid-column: 1; }
  .cell-card dl { grid-template-columns: repeat(2, 1fr); }
}
</style>
