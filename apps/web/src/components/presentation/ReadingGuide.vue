<script setup lang="ts">
defineProps<{
  levels: Array<{
    level_id: 'quick' | 'deep' | 'research'
    label: string
    summary: string
  }>
}>()
</script>

<template>
  <aside class="reading-guide" aria-label="阅读深度说明">
    <div v-for="(level, index) in levels" :key="level.level_id">
      <span>{{ index + 1 }}</span>
      <p><strong>{{ level.label }}</strong>{{ level.summary }}</p>
    </div>
  </aside>
</template>

<style scoped>
.reading-guide {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  border-block: 1px solid var(--line);
}

.reading-guide > div {
  display: grid;
  grid-template-columns: 28px 1fr;
  gap: 10px;
  padding: 15px 18px;
}

.reading-guide > div + div { border-left: 1px solid var(--line); }
.reading-guide span { color: var(--blue); font-family: var(--font-mono); font-size: 11px; }
.reading-guide p { margin: 0; color: var(--ink-faint); font-size: 12px; }
.reading-guide strong { display: block; color: var(--ink); }

@media (max-width: 680px) {
  .reading-guide { grid-template-columns: 1fr; }
  .reading-guide > div + div { border-top: 1px solid var(--line); border-left: 0; }
}
</style>
