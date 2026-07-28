<script setup lang="ts">
import type { EvidenceState } from '@/types/presentation'

defineProps<{
  state: EvidenceState
  label: string
}>()
</script>

<template>
  <span class="evidence-badge" :class="`evidence-badge--${state}`">
    <span aria-hidden="true">{{ state === 'code' ? '</>' : state === 'inference' ? '◇' : '●' }}</span>
    {{ label }}
  </span>
</template>

<style scoped>
.evidence-badge {
  display: inline-flex;
  gap: 6px;
  align-items: center;
  padding: 4px 8px;
  border: 1px solid var(--line);
  border-radius: 999px;
  color: var(--ink-soft);
  background: var(--surface);
  font-size: 11px;
}

.evidence-badge--verified {
  color: var(--olive);
}

.evidence-badge--code {
  color: var(--blue);
  font-family: var(--font-mono);
}

.evidence-badge--inference {
  border-style: dashed;
  color: var(--gold-strong);
}

.evidence-badge--editorial {
  color: var(--pink);
}
</style>
