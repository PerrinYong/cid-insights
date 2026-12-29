<script setup lang="ts">
import { computed, defineAsyncComponent, ref } from 'vue'
import { projectQuery, snapshot } from '@/projects/research-links'
const Citation = defineAsyncComponent(() => import('./CitationDialog.vue'))
const open = ref(false)

const props = defineProps<{ collection: string; row: Record<string, unknown> }>()
const query = computed(() => projectQuery(props.collection, props.row))
const cite = computed(() => snapshot(props.collection, props.row))
</script>

<template>
  <RouterLink v-if="query" class="research-projects" :to="{ path: '/projects', query }">
    在项目库查看全部 {{ row.count }} 个项目 <span aria-hidden="true">→</span>
  </RouterLink>
  <button v-if="cite" class="research-projects" @click="open = true">引用这项数据</button>
  <Citation v-if="open && cite" :item="cite" @close="open = false" />
</template>

<style scoped>
.research-projects { display: inline-block; color: var(--blue); font-size: 14px; font-weight: 650; padding-block: 8px; width: fit-content; }
.research-projects:hover { text-decoration: underline; text-underline-offset: 3px; }
button { display: block; background: transparent; cursor: pointer; }
</style>
