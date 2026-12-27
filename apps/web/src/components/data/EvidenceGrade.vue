<script setup lang="ts">
defineProps<{
  grade: 'strong' | 'moderate' | 'watch' | 'insufficient'
}>()

const labels = {
  strong: '强证据',
  moderate: '中等证据',
  watch: '继续观察',
  insufficient: '证据不足',
}
</script>

<template>
  <span class="evidence-grade" :class="`evidence-grade--${grade}`">
    <span aria-hidden="true"></span>{{ labels[grade] }}
  </span>
</template>

<style scoped>
.evidence-grade {
  display: inline-flex;
  gap: 7px;
  align-items: center;
  color: var(--ink-soft);
  font-family: var(--font-sans);
  font-size: 13px;
  font-weight: 700;
  letter-spacing: 0.04em;
}

.evidence-grade > span {
  width: 8px;
  height: 8px;
  border: 1px solid currentcolor;
  border-radius: 50%;
}

.evidence-grade--strong { color: var(--blue); }
.evidence-grade--strong > span { background: currentcolor; }
.evidence-grade--moderate { color: var(--olive); }
.evidence-grade--moderate > span { background: currentcolor; }
.evidence-grade--watch { color: var(--gold-strong); }
.evidence-grade--insufficient { color: var(--ink-faint); }
</style>
