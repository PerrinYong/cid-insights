import { english } from '@/locale'
import { aboutEn } from '@/content/about'
import { watchEffect } from 'vue'
import { useRoute, type RouteLocationNormalized } from 'vue-router'

import { catalog, collectionPage, metadata, missing, pending, unavailable, type Page } from './pages'

export function applyHead(route: RouteLocationNormalized, page: Page) {
  const path = route.path.replace(/\/+$/, '') || '/'
  const base = (import.meta.env.VITE_CID_API_BASE_URL || window.location.origin).replace(/\/+$/, '') +
    import.meta.env.BASE_URL.replace(/\/+$/, '')
  const head = metadata(path, route.query, page, base, english)
  document.title = head.title
  document.head.querySelectorAll('link[rel="alternate"][hreflang]').forEach(link => link.remove())
  for (const { lang, href } of head.alternates) {
    const link = document.createElement('link')
    link.rel = 'alternate'
    link.hreflang = lang
    link.href = href
    document.head.append(link)
  }
  for (const [key, value] of Object.entries({
    'og:locale': english ? 'en_US' : 'zh_CN',
    description: head.description, robots: head.robots,
    'og:title': head.title, 'og:description': head.description, 'og:url': head.canonical,
    'twitter:title': head.title, 'twitter:description': head.description,
  })) {
    const attribute = key.startsWith('og:') ? 'property' : 'name'
    const element = document.head.querySelector<HTMLMetaElement>('meta[' + attribute + '="' + key + '"]')
    if (element) element.content = value
  }
  const existing = document.head.querySelector<HTMLLinkElement>('link[rel="canonical"]')
  if (head.canonical) {
    const link = existing ?? document.createElement('link')
    link.rel = 'canonical'
    link.href = head.canonical
    if (!existing) document.head.append(link)
  } else existing?.remove()
  document.getElementById('cid-schema')?.remove()
  if (head.schema) {
    const script = document.createElement('script')
    script.type = 'application/ld+json'
    script.id = 'cid-schema'
    script.textContent = JSON.stringify(head.schema)
    document.head.append(script)
  }
}

export function routeHead(route: RouteLocationNormalized) {
  const path = route.path.replace(/\/+$/, '') || '/'
  if (english) {
    if (path === '/about') return applyHead(route, aboutEn.page)
    if (document.documentElement.dataset.cidPath !== path) {
      applyHead(route, { title: 'Loading', heading: '', description: 'Loading CID Insights', exclude: true })
    }
    return
  }
  const page = catalog[path] ?? (route.name === 'research-catalog' ? collectionPage(String(route.params.collection))
    : route.name === 'not-found' ? missing : pending)
  // Keep the server's resolved detail head until the first Vue fetch settles.
  if (page === pending && document.documentElement.dataset.cidPath === path) return
  applyHead(route, page)
}

export function useDetailHead(resolve: () => Page | undefined, error: () => string) {
  const route = useRoute()
  const owner = route.name
  watchEffect(() => {
    if (route.name !== owner) return
    const page = error() ? unavailable : resolve()
    if (page) applyHead(route, page)
  })
}
