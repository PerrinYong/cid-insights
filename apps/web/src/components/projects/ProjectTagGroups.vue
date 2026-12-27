<script setup lang="ts">
import { computed, ref } from 'vue'

import type { ServingProject } from '@/data/serving'
import { topicName } from '@/content/metric-labels'
import { labelDimensionValue } from '@/taxonomy/labels'

const expanded = ref(false)
function toggle(event: Event) {
  expanded.value = (event.currentTarget as HTMLDetailsElement).open
}
const props = defineProps<{ project: ServingProject; compact?: boolean }>()
type Tag = { label: string; value: string }
type Group = { name: string; tags: Tag[] }

function tags(dimension: string, values: Array<string | null | undefined>): Tag[] {
  return [...new Set(values.filter((value): value is string => Boolean(value)))].map((value) => ({ label: topicName(dimension), value: labelDimensionValue(dimension, value) }))
}

const groups = computed<Group[]>(() => [
  { name: '产品定位', tags: [
    ...tags('primary_domain', [props.project.primary_domain]),
    ...tags('primary_jtbd', [props.project.primary_jtbd]),
    ...tags('product_form', props.project.product_forms),
    ...tags('delivery_mode', props.project.delivery_modes),
  ] },
  { name: '用户与需求', tags: [
    ...tags('target_user', props.project.user_tags),
    ...tags('human_need', props.project.human_need_tags ?? []),
  ] },
  { name: '能力与商业', tags: [
    ...tags('capability', props.project.capability_tags),
    ...tags('ai_role', [props.project.ai_role]),
    ...tags('monetization_status', [props.project.monetization_status]),
    ...tags('pricing_model', props.project.pricing_models ?? []),
  ] },
  { name: '技术实现', tags: [
    ...tags('technical_domain', props.project.technical_domain_tags ?? []),
    ...tags('technical_layer', props.project.technical_layer_tags ?? []),
    ...tags('technology', props.project.technology_tags),
    ...tags('open_source', [props.project.open_source]),
  ] },
  { name: '项目状态', tags: [
    ...tags('status', [props.project.status]),
    ...tags('source_board', props.project.source_boards),
  ] },
].filter((group) => group.tags.length))

const total = computed(() => groups.value.reduce((sum, group) => sum + group.tags.length, 0))
const summary = computed(() => {
  if (!props.compact) return groups.value.flatMap(group => group.tags).slice(0, 9)
  return [
    ...tags('target_user', props.project.user_tags.slice(0, 1)),
    ...tags('primary_jtbd', [props.project.primary_jtbd]),
  ]
})
</script>

<template>
  <div class="project-tags">
    <div v-if="summary.length" class="project-tags__summary" aria-label="主要分析标签">
      <span v-for="tag in summary" :key="`${tag.label}-${tag.value}`" class="chip"><small>{{ tag.label }}</small>{{ tag.value }}</span>
    </div>
    <details v-if="total > summary.length" class="project-tags__details" @toggle="toggle">
      <summary>查看全部 {{ total }} 项标签</summary>
      <div v-if="expanded" class="project-tags__groups">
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
.project-tags small { color: var(--ink-faint); font-size: 12px; }
.project-tags__details summary { width: fit-content; color: var(--blue); cursor: pointer; font-size: 13px; font-weight: 500; }
.project-tags__groups { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; padding: 14px 0 4px; }
.project-tags__groups section { padding: 12px; border: 1px solid var(--line); border-radius: var(--radius-sm); background: var(--surface); }
.project-tags__groups h4 { margin: 0 0 8px; font-size: 12px; }
.project-tags__groups section > div { display: flex; gap: 6px; flex-wrap: wrap; }
.project-tags__groups span { display: inline-flex; padding: 4px 7px; border-radius: 6px; color: var(--ink-soft); background: var(--surface-muted); font-size: 13px; }
@media (max-width: 620px) { .project-tags__groups { grid-template-columns: 1fr; } }
</style>
