<script setup lang="ts">
import { onMounted, ref } from 'vue'

import DataLoadErrorNotice from '@/components/data/DataLoadErrorNotice.vue'
import DataLoadingNotice from '@/components/data/DataLoadingNotice.vue'
import Breadcrumbs from '@/components/layout/Breadcrumbs.vue'
import SectionNav from '@/components/layout/SectionNav.vue'
import ResearchDetails from '@/components/presentation/ResearchDetails.vue'
import { loadAssociationIndex, type AssociationIndexPayload } from '@/data/serving'
import { labelDimension } from '@/taxonomy/labels'

const index = ref<AssociationIndexPayload>()
const loadError = ref('')

async function loadPageData(): Promise<void> {
  loadError.value = ''
  try {
    index.value = await loadAssociationIndex()
  } catch (error) {
    loadError.value = error instanceof Error ? error.message : '无法读取关联规则摘要。'
  }
}

onMounted(loadPageData)
</script>

<template>
  <div class="page associations">
    <SectionNav section="analytics" />
    <Breadcrumbs current="关联组合" />
    <header class="page-header">
      <div>
        <p class="eyebrow">Association landscape</p>
        <h1 class="page-title">关联组合</h1>
        <p class="page-lede">哪些分析维度经常形成共同出现的组合？共现只表示同一项目中同时出现，不代表因果关系。</p>
        <p class="page-lede">
          当前 {{ index?.total ?? '—' }} 条正式关联规则全部参与下面的维度组合汇总；Web 不复制完整规则底表，
          以免把研究存储变成浏览器下载包。
        </p>
      </div>
    </header>

    <aside class="causal-warning">关联规则用于发现组合，不证明因果、质量、需求规模或商业成功。</aside>
    <DataLoadErrorNotice v-if="loadError" :message="loadError" @retry="loadPageData" />
    <DataLoadingNotice v-else-if="!index" message="正在读取关联结构摘要…" />

    <template v-else>
      <section class="boundary panel">
        <div>
          <p class="eyebrow">Public boundary</p>
          <h2>完整计算已保留，公开 Web 提供聚合后的关系地图。</h2>
          <p>
            每条规则及其项目集合继续保存在当前 Analytics、DuckDB / Parquet 和 RDS 中；这里汇总每组
            “前项维度 → 后项维度”包含的规则数与涉及项目数，既保留工作量，也避免发布完整研究底表。
          </p>
        </div>
        <strong>{{ index.total.toLocaleString('zh-CN') }}</strong>
      </section>

      <section class="pair-grid" aria-label="关联维度组合">
        <article v-for="pair in index.pair_summaries" :key="`${pair.antecedent_dimension}-${pair.consequent_dimension}`" class="pair-card panel">
          <div class="pair-card__statement">
            <strong>{{ labelDimension(pair.antecedent_dimension) }}</strong>
            <span aria-label="更常共同出现">→</span>
            <strong>{{ labelDimension(pair.consequent_dimension) }}</strong>
          </div>
          <dl>
            <div><dt>参与汇总的规则</dt><dd>{{ pair.rule_count.toLocaleString('zh-CN') }}</dd></div>
            <div><dt>涉及项目</dt><dd>{{ pair.project_count.toLocaleString('zh-CN') }}</dd></div>
          </dl>
        </article>
      </section>

      <ResearchDetails title="这份汇总没有公开什么？" summary="研究底表边界">
        <p>
          Web Release 不包含逐条支持度、置信度、Lift 和项目 ID 集合。需要复算或审计时，以同一数据版本的
          Analytics、DuckDB / Parquet 或 RDS 当前对象为准；关系矩阵和真实项目详情仍可在 Web 中继续下钻。
        </p>
      </ResearchDetails>
    </template>
  </div>
</template>

<style scoped>
.causal-warning { padding: 14px 18px; border-left: 3px solid var(--gold); color: #6e4a13; background: #fbf4e7; }
.boundary { display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: 28px; align-items: center; padding: 24px; }
.boundary h2 { margin: 4px 0 8px; }
.boundary p { margin-bottom: 0; color: var(--ink-soft); }
.boundary > strong { color: var(--blue); font-family: var(--font-display); font-size: clamp(44px, 7vw, 78px); }
.pair-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; }
.pair-card { display: grid; gap: 18px; padding: 20px; }
.pair-card__statement { display: grid; grid-template-columns: 1fr auto 1fr; gap: 14px; align-items: center; }
.pair-card__statement strong { font-size: 17px; }
.pair-card__statement span { color: var(--blue); font-size: 24px; }
.pair-card dl { display: grid; grid-template-columns: repeat(2, 1fr); margin: 0; border-top: 1px solid var(--line); }
.pair-card dl > div { padding: 11px 4px 0; }
.pair-card dt { color: var(--ink-faint); font-size: 10px; }
.pair-card dd { margin: 2px 0 0; font-family: var(--font-mono); }
@media (max-width: 760px) {
  .boundary, .pair-grid { grid-template-columns: 1fr; }
}
</style>
