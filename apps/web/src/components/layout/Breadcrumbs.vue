<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'

interface BreadcrumbItem {
  label: string
  to?: string
}

const props = defineProps<{ current?: string }>()
const route = useRoute()
const items = computed(
  () => (route.meta.breadcrumbs as BreadcrumbItem[] | undefined) ?? [],
)
</script>

<template>
  <nav v-if="items.length || current" class="breadcrumbs" aria-label="面包屑">
    <template v-for="item in items" :key="item.label">
      <RouterLink v-if="item.to" :to="item.to">{{ item.label }}</RouterLink>
      <span v-else>{{ item.label }}</span>
      <span aria-hidden="true">/</span>
    </template>
    <span v-if="current" aria-current="page">{{ current }}</span>
  </nav>
</template>

<style scoped>
.breadcrumbs { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; padding-top: 20px; color: var(--ink-faint); font-size: 12px; }
.breadcrumbs a { color: var(--blue); font-weight: 650; }
</style>
