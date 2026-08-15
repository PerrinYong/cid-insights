<script setup lang="ts">
import { ref, watch } from 'vue'

import DataLoadErrorNotice from '@/components/data/DataLoadErrorNotice.vue'
import DataLoadingNotice from '@/components/data/DataLoadingNotice.vue'
import ResearchDetails from '@/components/presentation/ResearchDetails.vue'
import {
  loadAssociationIndex,
  loadAssociationPage,
  loadProjectReferences,
  type AssociationIndexPayload,
  type AssociationRule,
} from '@/data/serving'
import { labelDimension, labelDimensionValue } from '@/taxonomy/labels'

const index = ref<AssociationIndexPayload>()
const rules = ref<AssociationRule[]>()
const projectNames = ref(new Map<string, string>())
const page = ref(1)
const loadError = ref('')
const percentage = new Intl.NumberFormat('zh-CN', { style: 'percent', maximumFractionDigits: 1 })

async function loadPageData(): Promise<void> {
  loadError.value = ''
  rules.value = undefined
  try {
    const [catalog, resultPage, references] = await Promise.all([
      loadAssociationIndex(),
      loadAssociationPage(page.value),
      loadProjectReferences(),
    ])
    index.value = catalog
    rules.value = resultPage.items
    projectNames.value = new Map(
      references.projects.map((project) => [project.project_id, project.project_name]),
    )
  } catch (error) {
    loadError.value = error instanceof Error ? error.message : '无法读取关联规则。'
  }
}

watch(page, loadPageData, { immediate: true })
</script>

<template>
  <div class="page associations">
    <header class="page-header">
      <div>
        <p class="eyebrow">Association rules</p>
        <h1 class="page-title">哪些特征比随机情况更常共同出现？</h1>
        <p class="page-lede">完整保留 {{ index?.total ?? '—' }} 条关联规则。支持度说明涉及多少项目，置信度说明前项出现时后项出现的比例，Lift 大于 1 表示共同出现得更频繁。</p>
      </div>
    </header>
    <aside class="causal-warning">关联规则用于发现组合，不证明因果、质量、需求规模或商业成功。</aside>
    <DataLoadErrorNotice v-if="loadError" :message="loadError" @retry="loadPageData" />
    <DataLoadingNotice v-else-if="!rules" message="正在读取完整关联规则页…" />

    <section v-else class="rule-list">
      <article v-for="(rule, ruleIndex) in rules" :key="`${page}-${ruleIndex}`" class="rule-card panel">
        <div class="rule-card__statement">
          <div><span>{{ labelDimension(rule.antecedent_dimension) }}</span><strong>{{ labelDimensionValue(rule.antecedent_dimension, rule.antecedent_value) }}</strong></div>
          <span aria-label="更常共同出现">→</span>
          <div><span>{{ labelDimension(rule.consequent_dimension) }}</span><strong>{{ labelDimensionValue(rule.consequent_dimension, rule.consequent_value) }}</strong></div>
        </div>
        <dl>
          <div><dt>项目数</dt><dd>{{ rule.support_count }}</dd></div>
          <div><dt>支持度</dt><dd>{{ percentage.format(rule.support) }}</dd></div>
          <div><dt>置信度</dt><dd>{{ percentage.format(rule.confidence) }}</dd></div>
          <div><dt>Lift</dt><dd>{{ rule.lift.toFixed(2) }}</dd></div>
        </dl>
        <ResearchDetails :title="`查看 ${rule.project_ids.length} 个项目`" summary="项目解释共同出现的具体场景">
          <div class="project-links">
            <RouterLink v-for="projectId in rule.project_ids" :key="projectId" :to="`/projects/${projectId}`">{{ projectNames.get(projectId) ?? '项目详情' }} →</RouterLink>
          </div>
        </ResearchDetails>
      </article>
    </section>

    <nav v-if="index" class="pagination" aria-label="关联规则分页">
      <button :disabled="page === 1" @click="page -= 1">上一页</button>
      <span>第 {{ page }} / {{ index.page_count }} 页</span>
      <button :disabled="page === index.page_count" @click="page += 1">下一页</button>
    </nav>
  </div>
</template>

<style scoped>
.causal-warning { padding: 14px 18px; border-left: 3px solid var(--gold); color: #6e4a13; background: #fbf4e7; }
.rule-list { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; }
.rule-card { display: grid; gap: 18px; align-content: start; padding: 20px; }
.rule-card__statement { display: grid; grid-template-columns: 1fr auto 1fr; gap: 14px; align-items: center; }
.rule-card__statement div { display: grid; }
.rule-card__statement div span { color: var(--ink-faint); font-size: 11px; }
.rule-card__statement div strong { font-size: 17px; }
.rule-card__statement > span { color: var(--blue); font-size: 24px; }
.rule-card dl { display: grid; grid-template-columns: repeat(4, 1fr); margin: 0; border-block: 1px solid var(--line); }
.rule-card dl > div { padding: 11px 4px; }
.rule-card dt { color: var(--ink-faint); font-size: 10px; }
.rule-card dd { margin: 2px 0 0; font-family: var(--font-mono); }
.project-links { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 7px; }
.project-links a { overflow: hidden; color: var(--blue); font-size: 12px; text-overflow: ellipsis; white-space: nowrap; }
.pagination { display: flex; gap: 14px; align-items: center; justify-content: center; }
.pagination button { padding: 8px 13px; border: 1px solid var(--line); border-radius: 999px; background: var(--surface); cursor: pointer; }
.pagination button:disabled { opacity: 0.45; }
.pagination span { color: var(--ink-faint); font-size: 12px; }
@media (max-width: 760px) {
  .rule-list { grid-template-columns: 1fr; }
  .rule-card dl { grid-template-columns: repeat(2, 1fr); }
}
</style>
