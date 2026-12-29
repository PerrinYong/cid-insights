import { english } from '@/locale'
import { rememberDirectory } from '@/projects/compare'
import { conflictingAxes } from '@/projects/groups'
import { createRouter, createWebHistory } from 'vue-router'

import { loadMacroReport, loadMacroReportIndex, loadOverview, loadProject, loadSignalIndex, loadTrendsAnalytics } from '@/data/serving-client'
import { hasAdminToken } from '@/data/admin-auth'
import { routes } from '@/router/routes'
import { routeHead } from '@/seo/head'

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL + (english ? 'en/' : '')),
  routes: english ? routes.filter(row => !row.path.startsWith('/admin/')).map(row =>
    row.redirect || row.name === 'about' || row.name === 'compare' ? row : { path: row.path, name: row.name, meta: row.meta, component: () => import('@/views/EnglishView.vue') }) : routes,
  async scrollBehavior(to, from, savedPosition) {
    // EnglishView replaces the page with a loading notice during navigation. A saved
    // scroll offset would be clamped to zero until the destination is rendered.
    // Same-directory paging and fragment links are positioned by EnglishView.
    if (english && (!savedPosition || to.hash || to.path === from.path)) {
      return savedPosition ?? { top: 0 }
    }
    const readers = {
      overview: ['.overview-page', '.hero', 90],
      'macro-report': ['.macro-report', '.reading-column', 150],
      project: ['.project-detail', '.project-hero', 90],
      projects: ['.library', 'tbody tr, .no-results', 90],
      compare: ['.compare', '.controls, .empty', 90],
      'matrix-detail': ['.matrix-detail', '.cell-card', 90],
      'chart-dataset': ['.chart-dataset', '.dataset-table', 90],
    } as const
    const reader = english && to.name !== 'compare' ? ['#main-content', '.en-edition', 0] as const : readers[to.name as keyof typeof readers]
    if (reader && (savedPosition || to.hash)) {
      // Wait for the real content before restoring scroll or following a shared section link.
      const [container, content, offset] = reader
      const root = document.querySelector(container)
      const ready = () => root?.querySelector(content + ', [role="alert"]')
      if (root && !ready()) {
        await new Promise<void>(resolve => {
          const observer = new MutationObserver(() => {
            if (!root.isConnected || ready()) finish()
          })
          const timeout = window.setTimeout(finish, 8000)
          function finish() {
            observer.disconnect()
            window.clearTimeout(timeout)
            resolve()
          }
          observer.observe(document.getElementById('main-content')!, { childList: true, subtree: true })
        })
      }
      if (router.currentRoute.value.fullPath !== to.fullPath) return false
      return savedPosition ?? { el: to.hash, top: offset }
    }
    if (to.name === 'projects' && from.name === 'projects' && !to.hash && !savedPosition) return false
    return savedPosition ?? (to.hash ? { el: to.hash, top: 120 } : { top: 0 })
  },
})

router.beforeEach((route, from) => {
  if (route.name === 'projects' && conflictingAxes(route.query)) {
    const { left, right, group, page, ...query } = route.query
    return { path: '/projects', query, replace: true }
  }
  if (route.meta.requiresAdmin && !hasAdminToken()) {
    return { path: '/admin/login', query: { redirect: route.fullPath } }
  }
  // HTML covers deep links. Start SPA reads before Vue Router resolves the view chunk.
  if (english || !from.matched.length || from.path === route.path) return
  const start = (request: Promise<unknown>) => { void request.catch(() => {}) }
  switch (route.name) {
    case 'project': start(loadProject(String(route.params.id))); break
    case 'macro-report': start(loadMacroReport(String(route.params.reportId))); break
    case 'reports': start(loadMacroReportIndex()); break
    case 'trends':
      start(loadTrendsAnalytics())
      start(loadSignalIndex())
      start(loadOverview())
      break
    case 'overview':
    case 'analytics':
    case 'analytics-overview':
    case 'analytics-monthly':
      start(loadOverview())
  }
})

router.afterEach((route, from, failure) => {
  if (failure) return
  if (route.name === 'projects') rememberDirectory(route.fullPath)
  if (from.matched.length) delete document.documentElement.dataset.cidPath
  routeHead(route)
})

export default router
