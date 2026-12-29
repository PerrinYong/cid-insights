<script setup lang="ts">
import { defineAsyncComponent, nextTick, ref, shallowRef, watch, watchPostEffect } from 'vue'
import { choices, chosen, toggleChoice } from '@/projects/compare'
import { loadSignalIndex } from '@/data/serving-client'
import GroupPanel from '@/components/projects/GroupPanel.vue'
import { scopeParams, type Groups } from '@/projects/groups'
import { snapshot, type Snapshot } from '@/projects/research-links'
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

const PeriodPanel = defineAsyncComponent(() => import('@/components/projects/PeriodPanel.vue'))
const Citation = defineAsyncComponent(() => import('@/components/projects/CitationDialog.vue'))
const citation = ref<Snapshot>()
const groups = ref<Groups>()
const facets = ref<Record<string, string[]>>()
const router = useRouter()
const route = useRoute()
const result = shallowRef<{ page: Page; body: string }>()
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
  if (name === 'analytics/signals/index') return loadSignalIndex() as Promise<T>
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
  groups.value = undefined
  exportFailed.value = false
  const path = route.path.replace(/\/+$/, '') || '/'
  try {
    const query = route.query
    const value = await resolveEnglish(path, query, read, async n => {
      const { filters, sort } = directoryQuery(query)
      const page = await searchDirectory(filters, sort, n, 'en', controller.signal, rows => matchingProjects(query, rows))
      if (!stale) groups.value = page.groups
      return page
    })
    if (path === '/projects' && !stale) facets.value = (await loadDirectoryCatalog()).facets
    if (stale) return
    result.value = value.page === missing ? { page: notFoundEn, body: '' } : value
  } catch {
    if (stale) return
    result.value = { page: unavailableEn, body: '' }
  }
  applyHead(route, result.value.page)
  await nextTick()
  if (stale) return
  const position = history.state?.readingTable
  if (position && !route.hash) body.value?.querySelector('.en-table')?.scrollTo(position.left, position.top)
  if (route.hash) document.getElementById(route.hash.slice(1))?.scrollIntoView()
  else if (pagedDirectory(previous)) {
    // Router scroll restoration runs while only the loading notice exists.
    const count = document.querySelector('.en-body > section > h2')
    const header = document.querySelector('.top-nav')?.getBoundingClientRect().bottom ?? 0
    if (count) window.scrollBy({ top: count.getBoundingClientRect().top - header - 12 })
  }
}, { immediate: true })

const body = ref<HTMLElement>()
watchPostEffect(() => {
  if (!result.value || !body.value) return
  for (const button of body.value.querySelectorAll<HTMLButtonElement>('button[data-compare]')) {
    const selected = chosen(button.dataset.compare!)
    button.disabled = !selected && choices.value.length === 3
    button.setAttribute('aria-pressed', String(selected))
    button.textContent = selected ? 'Remove from comparison' : 'Compare'
  }
})

function navigate(event: MouseEvent) {
  const cite = (event.target as Element).closest<HTMLButtonElement>('button[data-cite]')
  if (cite) {
    const item = JSON.parse(cite.dataset.cite!)
    citation.value = snapshot(String(route.params.datasetId), item)
    return
  }
  const toggle = (event.target as Element).closest<HTMLButtonElement>('button[data-compare]')
  if (toggle) return toggleChoice(toggle.dataset.compare!, toggle.dataset.name!)
  const a = (event.target as Element).closest('a')
  if (a && a.origin !== location.origin) {
    if (route.name === 'project') recordOutbound(event, a.closest('nav') ? 'project' : 'evidence')
    return
  }
  if (event.button || event.metaKey || event.ctrlKey || event.altKey || event.shiftKey) return
  if (!a || a.origin !== location.origin || !a.pathname.startsWith(root + '/')) return
  event.preventDefault()
  const table = a.closest('.en-table')
  if (table) history.replaceState({ ...history.state, readingTable: { top: table.scrollTop, left: table.scrollLeft } }, '')
  void router.push(a.pathname.slice(root.length) + a.search + a.hash)
}
function search(event: Event) {
  const query: Record<string, string> = {}
  for (const [key, value] of new FormData(event.target as HTMLFormElement))
    if (typeof value === 'string' && value.trim()) query[key] = value.trim()
  const scope = scopeParams(route.query)
  if (query.analysis !== 'approved') scope.window = undefined
  void router.push({ path: '/projects', query: { ...scope, ...query } })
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
    <PeriodPanel v-if="route.name === 'trends'" />
    <div v-if="route.name === 'projects' && !result.page.exclude">
      <GroupPanel v-if="facets" :facets="facets" :groups="groups" />
      <button type="button" :disabled="exporting" @click="exportMatches">{{ exporting ? 'Preparing…' : 'Export results as CSV' }}</button>
      <p v-if="exportFailed" role="alert">Could not export results. Try again.</p>
    </div>
    <RouterLink v-if="result.page === notFoundEn" to="/">Back to home</RouterLink>
    <a v-else-if="result.page === unavailableEn" role="alert" href="">Retry</a>
    <!-- Only the shared escaped HTML renderer supplies markup, never a raw API field. -->
    <div v-else ref="body" class="en-body" @click="navigate" @submit.prevent="search" v-html="result.body" />
  </div>
  <p v-else role="status">Loading…</p>
  <Citation v-if="citation" :item="citation" @close="citation = undefined" />
</template>
