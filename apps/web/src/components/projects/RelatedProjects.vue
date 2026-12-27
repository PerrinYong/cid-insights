<script setup lang="ts">
import { ref, shallowRef, watch } from 'vue'
import { loadProjectNames } from '@/data/serving-client'

const props = defineProps<{ ids: string[] }>()
const names = shallowRef(new Map<string, string>())
const failed = ref(false)
const loading = ref(false)
const limit = ref(0)
let sequence = 0

async function load() {
  const request = ++sequence
  failed.value = false
  loading.value = true
  const next = props.ids.slice(limit.value, limit.value + 40)
  try {
    const batch = await loadProjectNames(next)
    if (request !== sequence) return
    names.value = new Map([...names.value, ...batch])
    limit.value += next.length
  } catch {
    if (request === sequence) failed.value = true
  } finally {
    if (request === sequence) loading.value = false
  }
}

watch(() => props.ids, (ids, prior) => {
  if (prior && ids.length === prior.length && ids.every((id, i) => id === prior[i])) return
  limit.value = 0
  names.value = new Map()
  void load()
}, { immediate: true })
</script>

<template>
  <div v-if="ids.length" class="related-projects">
    <RouterLink v-for="id in ids.slice(0, limit)" :key="id" :to="`/projects/${id}`">{{ names.get(id) ?? '项目详情' }} →</RouterLink>
    <button v-if="failed" type="button" @click="load">项目名称读取失败，重试</button>
    <span v-else-if="loading" role="status">正在读取项目名称…</span>
    <button v-else-if="limit < ids.length" type="button" @click="load">再看 {{ Math.min(40, ids.length - limit) }} 个项目</button>
  </div>
</template>

<style scoped>
.related-projects { display: flex; flex-wrap: wrap; gap: 7px; margin-top: 8px; min-width: 160px; }
.related-projects a, button { padding: 4px 7px; border: 1px solid var(--line); border-radius: 5px; color: var(--blue); font-size: 12px; overflow-wrap: anywhere; }
button { cursor: pointer; background: var(--surface); }
</style>
