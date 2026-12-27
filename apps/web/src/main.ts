import { english } from '@/locale'
import { createApp } from 'vue'

import App from './App.vue'
import { installAnalytics } from './analytics'
import router from './router'
import { loadPresentation } from './data/serving'
import { installPresentationLabels } from './taxonomy/labels'
import './styles/tokens.css'
import './styles/base.css'

// Keep the independent first response readable while the route and its JSON load.
document.documentElement.lang = english ? 'en' : 'zh-CN'
const summary = document.querySelector<HTMLElement>('#app > .cid-summary')
summary?.remove()
if (__CID_FORMAMI__) installAnalytics(router, english)
createApp(App).use(router).mount('#app')
if (summary) {
  const original = location.pathname + location.search
  const content = document.getElementById('main-content')!
  const preview = document.createElement('section')
  preview.className = summary.className
  preview.append(...summary.childNodes)
  content.append(preview)
  content.classList.add('awaiting-page')
  const observer = new MutationObserver(finish)
  const unregister = router.afterEach(finish)
  function finish() {
    if (location.pathname + location.search === original) {
      // A heading can mount well before the listing or comparison is usable.
      // Ignore secondary loaders (e.g. the homepage's optional report feed).
      const primary = content.querySelector(':scope > :not(.cid-summary)')
      const failed = primary?.querySelector(':scope > [role="alert"]')
      if (failed) {
        content.classList.remove('awaiting-page')
        return
      }
      if (!primary?.querySelector('h1') || primary.querySelector(':scope > [aria-busy="true"]') ||
          primary.matches('[aria-busy="true"]')) return
    }
    content.classList.remove('awaiting-page')
    observer.disconnect()
    unregister()
    preview.remove()
  }
  observer.observe(document.getElementById('app')!, { childList: true, subtree: true, attributes: true, attributeFilter: ['aria-busy'] })
  finish()
}

// Presentation metadata enriches labels, but it must never delay the first usable shell.
if (!english) window.setTimeout(() => {
  void loadPresentation()
    .then(installPresentationLabels)
    .catch(() => {
      // The static labels remain a safe fallback when presentation metadata is unavailable.
    })
}, 1_000)
