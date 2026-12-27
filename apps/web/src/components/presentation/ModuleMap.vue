<script setup lang="ts">
const icons = {
  projects: 'M3 6h7l2 2h9v12H3z M8 13h8m-8 3h5',
  trends: 'M3 4v16h18M6 15l5-5 3 3 7-8m-5 0h5v5',
  reports: 'M5 3h10l4 4v14H5z M14 3v5h5M9 12h6m-6 4h4',
  overview: 'M4 20v-7h3v7z M11 20V4h3v16z M18 20V9h3v11z',
  month: 'M3 6h18v15H3z M7 3v5m10-5v5M3 11h18M7 15h3m4 0h3',
  relations: 'M4 3h6v6H4z M14 15h6v6h-6z M7 9v9h7M10 6h7v9',
}

defineProps<{
  modules: ReadonlyArray<{ icon: keyof typeof icons; label: string; summary: string; route: string }>
  label: string
}>()
</script>

<template>
  <nav class="module-map panel" :aria-label="label">
    <RouterLink v-for="item in modules" :key="item.route" :to="item.route">
      <svg viewBox="0 0 24 24" aria-hidden="true"><path :d="icons[item.icon]" /></svg>
      <div><strong>{{ item.label }}</strong><p>{{ item.summary }}</p></div>
      <svg viewBox="0 0 24 24" aria-hidden="true"><path d="m9 6 6 6-6 6" /></svg>
    </RouterLink>
  </nav>
</template>

<style scoped>
.module-map { overflow: hidden; display: grid; grid-auto-flow: column; grid-auto-columns: 1fr; }
.module-map a { display: grid; grid-template-columns: auto 1fr auto; gap: 14px; padding: 20px; align-items: center; min-width: 0; }
.module-map a + a { box-shadow: -1px 0 var(--line); }
.module-map a:hover, .module-map a:focus-visible { color: var(--blue); background: var(--blue-soft); }
svg { width: 23px; color: var(--blue); fill: none; stroke: currentColor; stroke-width: 1.7; stroke-linejoin: round; stroke-linecap: round; }
svg:last-child { width: 17px; }
strong { font-size: 17px; font-weight: 620; }
p { margin: 2px 0 0; color: var(--ink-soft); font-size: 14px; line-height: 1.6; }
@media (max-width: 1100px) {
  .module-map a { gap: 9px; padding: 15px; }
  .module-map:has(a:nth-child(4)) { grid-auto-flow: row; grid-template-columns: repeat(2, 1fr); }
}
@media (max-width: 820px) {
  .module-map, .module-map:has(a:nth-child(4)) { grid-auto-flow: row; grid-template-columns: 1fr; }
  .module-map a { padding: 10px 16px; gap: 14px; }
  .module-map a + a { box-shadow: 0 -1px var(--line); }
  strong { font-size: 16px; }
  p { font-size: 13px; margin-top: 0; }
}
</style>
