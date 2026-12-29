<script setup lang="ts">
import { defineAsyncComponent, nextTick, ref, shallowRef, watch } from 'vue'
import type { ServingProject } from '@/types/serving'
import { useRoute, useRouter } from 'vue-router'
import { exportDirectory, loadDirectoryCatalog, searchDirectory, loadProjectNames, loadReportProjects, readPublicDocument } from '@/data/serving-client'
import { label, terms } from '@/english/catalog'
import { directoryQuery, matchingProjects } from '@/english/projects'
import { resolveEnglish } from '@/english/resolve'
import { notFoundEn, unavailableEn } from '@/english/catalog'
import { applyHead } from '@/seo/head'
import { missing, pagination, type Page } from '@/seo/pages'
import '@/english/edition.css'
import { recordDownload, recordOutbound } from '@/analytics'

const router = useRouter()
const route = useRoute()
const result = shallowRef<{ page: Page; body: string; rows?: ServingProject[] }>()
const ProjectPair = defineAsyncComponent(() => import('@/components/projects/ProjectPair.vue'))
const DeferredAnalyticsChart = defineAsyncComponent(() => import('@/components/charts/DeferredAnalyticsChart.vue'))
const comparing = ref(false)
const selected = shallowRef<ServingProject[]>([])
function stopComparing() {
  comparing.value = false
  selected.value = []
}
watch(() => route.name, stopComparing)
const exporting = ref(false)
const exportFailed = ref(false)
async function exportMatches() {
  recordDownload()
  const query = route.query
  exporting.value = true
  exportFailed.value = false
  try {
    const { filters, sort } = directoryQuery(query)
    const [{ meta }, { downloadCsv }] = await Promise.all([loadDirectoryCatalog(), import('@/data/csv')])
    const projects = await exportDirectory(filters, sort, 'en', rows => matchingProjects(query, rows))
    const rows = projects.map(p => ({
      name: p.project_name, developer: p.developer_name, status: label(p.status), listed: p.collected_on,
      category: label(p.primary_domain), task: label(p.primary_jtbd), audience: terms(p.user_tags),
      formats: terms(p.product_forms), features: terms(p.capability_tags), technologies: terms(p.technology_tags),
      analysis: label(p.analysis_status), id: p.project_id,
    }))
    const columns = ['name', 'developer', 'status', 'listed', 'category', 'task', 'audience', 'formats',
      'features', 'technologies', 'analysis', 'id'].map(key => ({ key, label: key === 'id' ? 'Project ID' : label(key) }))
    downloadCsv('cid-insights-en-' + meta.data_version + '.csv', columns, rows)
  } catch {
    exportFailed.value = true
  } finally {
    exporting.value = false
  }
}
function read<T>(name: string): Promise<T | null> {
  if (name.startsWith('project-reference/')) {
    const id = name.slice('project-reference/'.length)
    return loadProjectNames([id]).then(names => ({
      projects: names.has(id) ? [{ project_id: id, project_name: names.get(id) }] : [],
    }) as T)
  }
  if (name === 'projects/index') return loadDirectoryCatalog() as Promise<T>
  if (name.startsWith('report-projects/')) return loadReportProjects(name.slice('report-projects/'.length)) as Promise<T>
  return readPublicDocument<T>(name)
}

const root = import.meta.env.BASE_URL + 'en'
function pagedDirectory(previous?: string) {
  if (!previous || route.name !== 'projects') return false
  const from = router.resolve(previous)
  if (from.name !== 'projects' || pagination('/projects', from.query) === pagination('/projects', route.query)) return false
  // A search or a sort can also reset the page number.
  const filters = (path: string) => {
    const params = new URL(path, location.origin).searchParams
    params.delete('page')
    params.sort()
    return params.toString()
  }
  return filters(previous) === filters(route.fullPath)
}

watch(() => route.fullPath, async (_, previous, onCleanup) => {
  let stale = false
  const controller = new AbortController()
  onCleanup(() => { stale = true; controller.abort() })
  result.value = undefined
  exportFailed.value = false
  const path = route.path.replace(/\/+$/, '') || '/'
  try {
    const query = route.query
    const value = await resolveEnglish(path, query, read, n => {
      const { filters, sort } = directoryQuery(query)
      return searchDirectory(filters, sort, n, 'en', controller.signal, rows => matchingProjects(query, rows))
    })
    if (stale) return
    result.value = value.page === missing ? { page: notFoundEn, body: '' } : value
  } catch {
    if (stale) return
    result.value = { page: unavailableEn, body: '' }
  }
  applyHead(route, result.value.page)
  await nextTick()
  if (stale) return
  if (route.hash) document.getElementById(route.hash.slice(1))?.scrollIntoView()
  else if (pagedDirectory(previous)) {
    // Router scroll restoration runs while only the loading notice exists.
    const count = document.querySelector('.en-body > section > h2')
    const header = document.querySelector('.top-nav')?.getBoundingClientRect().bottom ?? 0
    const selection = document.querySelector('.pair-bar')?.getBoundingClientRect().height ?? 0
    if (count) window.scrollBy({ top: count.getBoundingClientRect().top - header - selection - 12 })
  }
}, { immediate: true })

function navigate(event: MouseEvent) {
  const a = (event.target as Element).closest('a')
  if (a && a.origin !== location.origin) {
    if (route.name === 'project') recordOutbound(event, a.closest('nav') ? 'project' : 'evidence')
    return
  }
  if (event.button || event.metaKey || event.ctrlKey || event.altKey || event.shiftKey) return
  if (!a || a.origin !== location.origin || !a.pathname.startsWith(root + '/')) return
  event.preventDefault()
  void router.push(a.pathname.slice(root.length) + a.search + a.hash)
}
function search(event: Event) {
  const query: Record<string, string> = {}
  for (const [key, value] of new FormData(event.target as HTMLFormElement))
    if (typeof value === 'string' && value.trim()) query[key] = value.trim()
  void router.push({ path: '/projects', query })
}
</script>

<template>
  <div v-if="result" class="en-edition">
    <nav v-if="route.path.startsWith('/analytics/')" aria-label="Explore data">
      <RouterLink to="/analytics">Data &amp; trends</RouterLink>
      <RouterLink to="/analytics/overview">Overview</RouterLink>
      <RouterLink to="/analytics/monthly">Monthly</RouterLink>
      <RouterLink to="/analytics/trends">Trends</RouterLink>
      <RouterLink to="/analytics/relationships">Relationships</RouterLink>
      <RouterLink to="/analytics/research/charts">Charts</RouterLink>
    </nav>
    <RouterLink v-else-if="route.name === 'project'" to="/projects">← All projects</RouterLink>
    <RouterLink v-else-if="route.name === 'macro-report'" to="/reports">← Research reports</RouterLink>
    <header>
      <h1>{{ result.page.heading }}</h1>
      <p>{{ result.page.description }}</p>
    </header>
    <div v-if="route.name === 'projects' && !result.page.exclude" class="directory-actions">
      <button type="button" :disabled="exporting" @click="exportMatches">{{ exporting ? 'Preparing…' : 'Export results as CSV' }}</button>
      <button type="button" class="pair-toggle" :aria-pressed="comparing"
        @click="comparing ? stopComparing() : comparing = true">Compare</button>
      <p v-if="exportFailed" role="alert">Could not export results. Try again.</p>
    </div>
    <ProjectPair v-if="comparing && route.name === 'projects'" v-model="selected" :rows="result.rows" @cancel="stopComparing" />
    <RouterLink v-if="result.page === notFoundEn" to="/">Back to home</RouterLink>
    <a v-else-if="result.page === unavailableEn" role="alert" href="">Retry</a>
    <!-- Only the shared escaped HTML renderer supplies markup, never a raw API field. -->
    <template v-else>
      <DeferredAnalyticsChart v-if="route.name === 'analytics-overview'" chart-id="chart-iso_week-source-activity" />
      <div class="en-body" @click="navigate" @submit.prevent="search" v-html="result.body" />
    </template>
  </div>
  <p v-else role="status">Loading…</p>
</template>

<style scoped>
.directory-actions .pair-toggle { margin-left: 10px; }
.directory-actions .pair-toggle[aria-pressed="true"] { border-color: var(--blue); }
@media (max-width: 390px) {
  .en-edition .directory-actions button { padding-inline: 10px; }
}
</style>
