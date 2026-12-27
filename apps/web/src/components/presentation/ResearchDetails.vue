<script setup lang="ts">
import { ref } from 'vue'

const props = withDefaults(
  defineProps<{
    title?: string
    summary?: string
    open?: boolean
    lazy?: boolean
  }>(),
  {
    title: '研究详情',
    summary: '查看样本、口径、引用、限制与完整数据。',
    open: false,
  },
)
const expanded = ref(props.open)
function toggle(event: Event) {
  expanded.value = (event.currentTarget as HTMLDetailsElement).open
}
</script>

<template>
  <details class="research-details panel" :open="open" @toggle="toggle">
    <summary>
      <span>
        <strong>{{ title }}</strong>
        <small>{{ summary }}</small>
      </span>
      <span aria-hidden="true"><span class="expand">展开</span><span class="collapse">收起</span></span>
    </summary>
    <div v-if="!lazy || expanded" class="research-details__content"><slot /></div>
  </details>
</template>

<style scoped>
.research-details { overflow: hidden; }
.research-details[open] .expand, .research-details:not([open]) .collapse { display: none; }
.research-details summary:focus-visible { outline-offset: -3px; }
.research-details summary {
  display: flex;
  min-height: 70px;
  gap: 20px;
  align-items: center;
  justify-content: space-between;
  padding: 16px 20px;
  cursor: pointer;
  list-style: none;
}
.research-details summary::-webkit-details-marker { display: none; }
.research-details summary > span:first-child { display: grid; }
.research-details summary > span:last-child { color: var(--blue); font-size: 12px; }
.research-details small { color: var(--ink-faint); font-weight: 400; }
.research-details[open] summary { border-bottom: 1px solid var(--line); }
.research-details__content { padding: 20px; }
</style>
