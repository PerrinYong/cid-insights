<script setup lang="ts">
import { analysisStateLabels } from '@/components/data/analysis-state'
import type { AnalysisState } from '@/types/presentation'

const props = defineProps<{
  state: AnalysisState
}>()
</script>

<template>
  <span class="status-pill" :class="`status-pill--${props.state}`">
    <span aria-hidden="true" class="status-pill__mark"></span>
    {{ analysisStateLabels[props.state] }}
  </span>
</template>

<style scoped>
.status-pill {
  display: inline-flex;
  gap: 6px;
  align-items: center;
  color: var(--ink-soft);
  font-size: 12px;
  font-weight: 650;
}

.status-pill__mark {
  width: 7px;
  height: 7px;
  border: 1px solid currentColor;
  border-radius: 50%;
}

.status-pill--verified .status-pill__mark {
  border-color: var(--olive);
  background: var(--olive);
}

.status-pill--review {
  color: var(--gold);
}

.status-pill--review .status-pill__mark {
  border-radius: 2px;
  background: transparent;
  transform: rotate(45deg);
}

.status-pill--pending {
  color: var(--ink-faint);
}
</style>
