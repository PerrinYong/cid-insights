<script setup lang="ts">
import { onMounted, ref, shallowRef } from 'vue'
import { loadProjectNames } from '@/data/serving-client'

defineProps<{ ids: string[] }>()
const names = shallowRef<ReadonlyMap<string, string>>()
const failed = ref(false)
const limit = ref(40)
async function load() {
  failed.value = false
  try { names.value = await loadProjectNames() }
  catch { failed.value = true }
}
onMounted(load)
</script>

<template>
  <div v-if="ids.length" class="related-projects">
    <button v-if="failed" type="button" @click="load">项目名称读取失败，重试</button>
    <span v-else-if="!names" role="status">正在读取项目名称…</span>
    <template v-else>
      <RouterLink v-for="id in ids.slice(0, limit)" :key="id" :to="`/projects/${id}`">{{ names.get(id) ?? '项目详情' }} →</RouterLink>
      <button v-if="limit < ids.length" type="button" @click="limit += 40">再看 {{ Math.min(40, ids.length - limit) }} 个项目</button>
    </template>
  </div>
</template>

<style scoped>
.related-projects { display: flex; flex-wrap: wrap; gap: 7px; margin-top: 8px; min-width: 160px; }
.related-projects a, button { padding: 4px 7px; border: 1px solid var(--line); border-radius: 5px; color: var(--blue); font-size: 12px; overflow-wrap: anywhere; }
button { cursor: pointer; background: var(--surface); }
</style>
