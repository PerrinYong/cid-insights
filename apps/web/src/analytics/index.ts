import type { Router } from 'vue-router'
import { computed, ref } from 'vue'
import { allowedOrigin, consentKey, publicPage, readConsent, type AnalyticsPreference } from './policy'
import type { startReader } from './reader'

const preference = ref<AnalyticsPreference>('unknown')
export const analyticsEnabled = computed(() => preference.value === 'automatic' || preference.value === 'granted')
export const saveFailed = ref(false)
export const privacySignal = () => ['1', 'yes'].includes(navigator.doNotTrack ?? '') ||
  ('globalPrivacyControl' in navigator && navigator.globalPrivacyControl === true)
let reader: ReturnType<typeof startReader> | undefined
let resume: () => void
let generation = 0

function restore() {
  try { return readConsent(window.localStorage) } catch { return 'unknown' as const }
}

function stop() {
  generation++
  reader?.stop()
  reader = undefined
}

export function chooseConsent(state: 'granted' | 'withdrawn') {
  if (state === 'granted' && privacySignal()) return
  if (state === 'withdrawn') stop()
  preference.value = state
  saveFailed.value = false
  try {
    localStorage.setItem(consentKey, state)
  } catch {
    // Reloading would restore the old preference and could resume tracking.
    saveFailed.value = true
    if (state === 'withdrawn') return
  }
  if (state === 'withdrawn') location.reload()
  else if (state === 'granted') resume()
}

export function installAnalytics(router: Router, english: boolean) {
  const config = __CID_FORMAMI__
  if (!config || !allowedOrigin(config.environment, location)) return
  preference.value = restore()
  const current = () => publicPage(router.currentRoute.value.name, english)
  resume = () => {
    if (reader || !analyticsEnabled.value || privacySignal() || !current()) return
    const attempt = ++generation
    void import('./reader').then(({ startReader }) => {
      if (attempt !== generation || !analyticsEnabled.value || !current() || privacySignal()) return
      reader = startReader(config, english)
      reader.enter(current())
    }).catch(() => { /* Analytics is optional, including the local SDK chunk. */ })
  }
  router.afterEach((to, from, failure) => {
    if (failure || to.path === from.path && from.matched.length) return
    if (privacySignal()) stop()
    else if (!reader) resume()
    else reader.enter(current())
  })
  const synchronize = () => {
    if (saveFailed.value && !analyticsEnabled.value) return
    const wasEnabled = analyticsEnabled.value
    preference.value = restore()
    if (!analyticsEnabled.value || privacySignal()) {
      stop()
      if (wasEnabled && !privacySignal()) location.reload()
    } else if (!wasEnabled) {
      resume()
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
