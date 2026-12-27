import { createRouter, createWebHistory } from 'vue-router'

import { hasAdminToken } from '@/data/admin-auth'
import {
  DEFAULT_DOCUMENT_DESCRIPTION,
  DEFAULT_DOCUMENT_TITLE,
  routes,
} from '@/router/routes'

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes,
  async scrollBehavior(to, _from, savedPosition) {
    if (to.name === 'macro-report' && (savedPosition || to.hash)) {
      // A loading placeholder cannot accommodate a saved reading position.
      const report = document.querySelector('.macro-report')
      if (report && !report.querySelector('.reading-column, [role="alert"]')) {
        await new Promise<void>(resolve => {
          const observer = new MutationObserver(() => {
            if (!report.isConnected || report.querySelector('.reading-column, [role="alert"]')) finish()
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
      return savedPosition ?? { el: to.hash, top: 150 }
    }
    return savedPosition ?? (to.hash ? { el: to.hash, top: 120 } : { top: 0 })
  },
})

router.beforeEach((route) => {
  if (route.meta.requiresAdmin && !hasAdminToken()) {
    return { path: '/admin/login', query: { redirect: route.fullPath } }
  }
})

router.afterEach((route) => {
  document.title =
    typeof route.meta.title === 'string' ? route.meta.title : DEFAULT_DOCUMENT_TITLE
  document
    .querySelector<HTMLMetaElement>('meta[name="description"]')
    ?.setAttribute(
      'content',
      typeof route.meta.description === 'string'
        ? route.meta.description
        : DEFAULT_DOCUMENT_DESCRIPTION,
    )
  // A deployment sets its public HTTPS origin. Local previews use their own origin.
  const canonical = document.querySelector<HTMLLinkElement>('link[rel="canonical"]')
  if (route.meta.noIndex) {
    canonical?.remove()
  } else {
    const link = canonical ?? document.createElement('link')
    link.rel = 'canonical'
    const origin = import.meta.env.VITE_CID_API_BASE_URL || window.location.origin
    link.href = new URL(router.resolve({ path: route.path }).href, origin).href
    if (!canonical) document.head.append(link)
  }
  const robots = document.querySelector<HTMLMetaElement>('meta[name="robots"]')
  robots?.setAttribute('content', route.meta.noIndex ? 'noindex,nofollow' : 'index,follow,max-image-preview:large')
})

export default router
