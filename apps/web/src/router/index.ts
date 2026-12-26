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
  scrollBehavior: (to, _from, savedPosition) => savedPosition ?? (to.hash ? { el: to.hash, top: 120 } : { top: 0 }),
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
