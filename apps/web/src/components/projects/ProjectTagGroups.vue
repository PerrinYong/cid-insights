<script setup lang="ts">
import { computed } from 'vue'

import type { ServingProject } from '@/data/serving'
import { labelDimensionValue } from '@/taxonomy/labels'

const props = defineProps<{ project: ServingProject; compact?: boolean }>()
type Tag = { label: string; value: string }
type Group = { name: string; tags: Tag[] }

function tags(label: string, dimension: string, values: Array<string | null | undefined>): Tag[] {
  return [...new Set(values.filter((value): value is string => Boolean(value)))].map((value) => ({ label, value: labelDimensionValue(dimension, value) }))
}

const groups = computed<Group[]>(() => [
  { name: '产品定位', tags: [
    ...tags('领域', 'primary_domain', [props.project.primary_domain]),
    ...tags('用户任务', 'primary_jtbd', [props.project.primary_jtbd]),
    ...tags('产品形态', 'product_form', props.project.product_forms),
    ...tags('交付方式', 'delivery_mode', props.project.delivery_modes),
  ] },
  { name: '用户与需求', tags: [
    ...tags('目标用户', 'target_user', props.project.user_tags),
    ...tags('人类需要', 'human_need', props.project.human_need_tags ?? []),
  ] },
  { name: '能力与商业', tags: [
    ...tags('核心能力', 'capability', props.project.capability_tags),
    ...tags('AI 角色', 'ai_role', [props.project.ai_role]),
    ...tags('商业化', 'monetization_status', [props.project.monetization_status]),
    ...tags('定价', 'pricing_model', props.project.pricing_models ?? []),
  ] },
  { name: '技术实现', tags: [
    ...tags('技术范畴', 'technical_domain', props.project.technical_domain_tags ?? []),
    ...tags('技术层级', 'technical_layer', props.project.technical_layer_tags ?? []),
    ...tags('明确技术', 'technology', props.project.technology_tags),
    ...tags('开源', 'open_source', [props.project.open_source]),
  ] },
  { name: '项目状态', tags: [
    ...tags('状态', 'status', [props.project.status]),
    ...tags('来源', 'source_board', props.project.source_boards),
  ] },
].filter((group) => group.tags.length))

const total = computed(() => groups.value.reduce((sum, group) => sum + group.tags.length, 0))
const summary = computed(() => groups.value.flatMap((group) => group.tags).slice(0, props.compact ? 6 : 9))
</script>

<template>
  <div class="project-tags">
    <div class="project-tags__summary" aria-label="主要分析标签">
      <span v-for="tag in summary" :key="`${tag.label}-${tag.value}`" class="chip"><small>{{ tag.label }}</small>{{ tag.value }}</span>
    </div>
    <details v-if="total > summary.length" class="project-tags__details">
      <summary>展开全部 {{ total }} 项分析标签</summary>
      <div class="project-tags__groups">
        <section v-for="group in groups" :key="group.name">
          <h4>{{ group.name }}</h4>
          <div><span v-for="tag in group.tags" :key="`${tag.label}-${tag.value}`"><small>{{ tag.label }}</small>{{ tag.value }}</span></div>
        </section>
      </div>
    </details>
  </div>
</template>

<style scoped>
.project-tags { display: grid; gap: 10px; }
.project-tags__summary { display: flex; gap: 6px; flex-wrap: wrap; }
.project-tags__summary .chip, .project-tags__groups span { gap: 5px; }
.project-tags small { color: var(--ink-faint); font-size: 9px; }
.project-tags__details summary { width: fit-content; color: var(--blue); cursor: pointer; font-size: 12px; font-weight: 700; }
.project-tags__groups { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; padding: 14px 0 4px; }
.project-tags__groups section { padding: 12px; border: 1px solid var(--line); border-radius: var(--radius-sm); background: var(--surface); }
.project-tags__groups h4 { margin: 0 0 8px; font-size: 12px; }
.project-tags__groups section > div { display: flex; gap: 6px; flex-wrap: wrap; }
.project-tags__groups span { display: inline-flex; padding: 4px 7px; border-radius: 6px; color: var(--ink-soft); background: var(--surface-muted); font-size: 11px; }
@media (max-width: 620px) { .project-tags__groups { grid-template-columns: 1fr; } }
</style>
