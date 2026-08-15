<script setup lang="ts">
import type { PresentationModule } from '@/data/serving'

defineProps<{
  modules: PresentationModule[]
  compact?: boolean
}>()

const moduleMarks: Record<PresentationModule['module_id'], string> = {
  overview: '01',
  projects: '02',
  analytics: '03',
  reports: '04',
  insights: '03',
  data: '04',
}
</script>

<template>
  <nav class="module-map" :class="{ 'module-map--compact': compact }" aria-label="网站模块地图">
    <RouterLink
      v-for="module in modules"
      :key="module.module_id"
      class="module-map__item panel"
      :to="module.route"
    >
      <span class="module-map__mark" aria-hidden="true">{{ moduleMarks[module.module_id] }}</span>
      <div>
        <strong>{{ module.label }}</strong>
        <p>{{ module.summary }}</p>
        <small>{{ module.tasks.join(' · ') }}</small>
      </div>
    </RouterLink>
  </nav>
</template>

<style scoped>
.module-map {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
}

.module-map__item {
  display: grid;
  min-height: 190px;
  grid-template-columns: 32px minmax(0, 1fr);
  gap: 14px;
  padding: 20px;
  transition: border-color 160ms ease, transform 160ms ease;
}

.module-map__item:hover {
  border-color: var(--blue);
  transform: translateY(-2px);
}

.module-map__mark {
  color: var(--blue);
  font-family: var(--font-mono);
  font-size: 11px;
  font-weight: 700;
}

.module-map strong {
  font-size: 19px;
}

.module-map p {
  margin: 7px 0 14px;
  color: var(--ink-soft);
  font-size: 13px;
}

.module-map small {
  color: var(--ink-faint);
  font-size: 11px;
}

.module-map--compact .module-map__item {
  min-height: 150px;
}

@media (max-width: 960px) {
  .module-map { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}

@media (max-width: 560px) {
  .module-map { grid-template-columns: 1fr; }
  .module-map__item { min-height: 0; }
}
</style>
