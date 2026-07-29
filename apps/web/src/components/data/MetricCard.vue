<script setup lang="ts">
import type { OverviewMetric } from '@/types/presentation'

defineProps<{
  metric: OverviewMetric
}>()
</script>

<template>
  <article class="metric-card" :class="`metric-card--${metric.tone}`">
    <span class="metric-card__label">{{ metric.label }}</span>
    <strong class="metric-card__value">{{ metric.value }}</strong>
    <span class="metric-card__context">{{ metric.context }}</span>
  </article>
</template>

<style scoped>
.metric-card {
  display: grid;
  min-height: 132px;
  align-content: space-between;
  padding: 18px;
  border-top: 2px solid var(--ink);
  background: rgb(251 250 247 / 0.58);
}

.metric-card--blue {
  border-top-color: var(--blue);
}

.metric-card--gold {
  border-top-color: var(--gold);
}

.metric-card__label {
  color: var(--ink-soft);
  font-size: 13px;
}

.metric-card__value {
  margin-block: 6px;
  font-family: var(--font-mono);
  font-size: clamp(28px, 3vw, 40px);
  font-weight: 600;
  font-variant-numeric: tabular-nums;
  letter-spacing: 0;
  line-height: 1;
}

.metric-card__context {
  color: var(--ink-faint);
  font-size: 12px;
}
</style>
