<script setup lang="ts">
import { choices, compareTo, toggleChoice } from '@/projects/compare'
import { english } from '@/locale'
</script>
<template>
  <aside v-if="choices.length" class="compare-tray panel" :aria-label="english ? 'Comparison' : '项目对比'">
    <strong aria-live="polite">{{ english ? 'Selected' : '已选' }} {{ choices.length }}/3</strong>
    <button v-for="p in choices" :key="p.id" :title="p.name" :aria-label="(english ? 'Remove ' : '移除 ') + p.name" @click="toggleChoice(p.id, p.name)">
      <span>{{ p.name }}</span> ×
    </button>
    <button @click="choices = []">{{ english ? 'Clear' : '清空' }}</button>
    <RouterLink v-if="choices.length >= 2" :to="compareTo(choices)">{{ english ? 'Compare projects' : '开始对比' }} →</RouterLink>
    <small v-if="choices.length === 3">{{ english ? 'Remove one to add another.' : '已选满，先移除一项再添加。' }}</small>
    <small v-if="choices.length === 1">{{ english ? 'Pick one more.' : '再选一个项目即可对比。' }}</small>
  </aside>
</template>
<style scoped>
.compare-tray { position: sticky; bottom: 8px; z-index: 5; display: flex; align-items: center; flex-wrap: wrap; gap: 4px 12px; background: var(--surface); padding: 8px 14px; box-shadow: var(--shadow-soft); font-size: 14px; margin-top: 18px; }
button, a { display: flex; align-items: center; gap: 4px; background: transparent; color: var(--blue); min-height: 34px; cursor: pointer; }
button span { max-width: min(28vw, 160px); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
a { font-weight: 700; }
small { color: var(--ink-soft); }
@media(max-width: 680px) { .compare-tray { gap: 0 9px; font-size: 13px; padding: 6px 10px; } button span { max-width: 20vw; } }
</style>
