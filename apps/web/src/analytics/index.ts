import type { Router } from 'vue-router'
import type { ConsentState } from '@seetheforest/formami-sdk/core'
import { ref } from 'vue'
import { allowedOrigin, consentKey, publicPage, readConsent } from './policy'
import type { startReader } from './reader'

export const consent = ref<ConsentState>('unknown')
export const privacySignal = () => ['1', 'yes'].includes(navigator.doNotTrack ?? '') ||
  ('globalPrivacyControl' in navigator && navigator.globalPrivacyControl === true)
let reader: ReturnType<typeof startReader> | undefined
let resume: () => void
let generation = 0

function restore() {
  try { return readConsent(window.localStorage) } catch { return 'unknown' as const }
}

export function chooseConsent(state: 'granted' | 'denied' | 'withdrawn') {
  if (state === 'granted' && privacySignal()) return
  if (state !== 'granted') {
    generation++
    reader?.stop()
    reader = undefined
  }
  consent.value = state
  try {
    localStorage.setItem(consentKey, state)
  } catch {
    try { localStorage.removeItem(consentKey) } catch { /* Storage is inaccessible. */ }
  }
  if (state === 'withdrawn') location.reload()
  else if (state === 'granted') resume()
}

export function installAnalytics(router: Router, english: boolean) {
  const config = __CID_FORMAMI__
  if (!config || !allowedOrigin(config.environment, location)) return
  consent.value = restore()
  const current = () => publicPage(router.currentRoute.value.name, english)
  resume = () => {
    if (reader || consent.value !== 'granted' || privacySignal() || !current()) return
    const attempt = ++generation
    void import('./reader').then(({ startReader }) => {
      if (attempt !== generation || !current() || privacySignal()) return
      reader = startReader(config, english)
      reader.enter(current())
    }).catch(() => { /* Analytics is optional, including the local SDK chunk. */ })
  }
  router.afterEach((to, from, failure) => {
    if (failure || to.path === from.path && from.matched.length) return
    if (!reader) resume()
    else reader.enter(current())
  })
  const synchronize = () => {
    if (consent.value === 'granted' && (restore() !== 'granted' || privacySignal())) {
      generation++
      reader?.stop()
      reader = undefined
      location.reload()
    }
  }
  window.addEventListener('storage', event => {
    if (event.key === null || event.key === consentKey) synchronize()
  })
  window.addEventListener('pageshow', event => { if (event.persisted) synchronize() })
}

export function recordDownload() { reader?.download() }
export function recordOutbound(event: MouseEvent, category: 'project' | 'evidence' | 'author' | 'directory') {
  if (!reader || !(event.target instanceof Element)) return
  const link = event.target.closest('a')
  if (link) reader.outbound(link.href, category)
}
