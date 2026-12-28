import { createWebAnalytics } from '@seetheforest/formami-sdk/web'
import { attribution, outboundDomain, publicPage } from './policy'

type Page = NonNullable<ReturnType<typeof publicPage>>

// The caller applies the public route, opt-out and browser privacy checks before loading the SDK.
export function startReader(config: NonNullable<typeof __CID_FORMAMI__>, english: boolean) {
  const entry = attribution(document.referrer, new URLSearchParams(location.search).get('utm_medium'))
  const staging = config.environment === 'staging'
  const sample = { synthetic: staging, ...(staging ? { run_id: crypto.randomUUID() } : {}) }
  let current: Page | undefined
  let previous: Page | undefined
  let pageId = ''
  let seq = 0
  let visible = 0
  let active = 0
  let depth = 0
  let scrolled = false
  let frame = 0
  let last = 0
  let engagedUntil = 0
  let showing = false
  const context = () => ({
    path: current?.path ?? '/',
    title: 'CID Insights',
    referrer: previous ? 'https://cidinsight.cn' + previous.path : entry.referrer,
  })
  const client = createWebAnalytics({
    endpoint: 'https://umami.seetheforest.net', websiteId: config.websiteId,
    product: 'cid-insights', productVersion: config.version, environment: config.environment,
    hostname: 'cidinsight.cn', domains: staging ? ['127.0.0.1', 'localhost'] : ['cidinsight.cn'], surface: 'web',
    locale: english ? 'en' : 'zh-CN', channel: entry.channel, accessType: navigator.webdriver ? 'automated' : 'manual',
    initialConsent: 'granted', autoTrack: false, performance: false, allowUtm: false,
    eventPage: context, queueCapacity: 32, timeoutMs: 2000,
  })
  const listeners = new AbortController()
  const options = { passive: true, signal: listeners.signal }
  let timer: number | undefined
  function tick() {
    const now = performance.now()
    if (showing) {
      visible += now - last
      active += Math.max(0, Math.min(engagedUntil, now) - last)
    }
    last = now
  }
  function snapshot() {
    if (!current) return
    tick()
    client.track('page_summary', {
      ...sample, page_id: pageId, page_key: current.key, snapshot_seq: ++seq,
      ...(previous ? { previous_key: previous.key } : {}),
      visible_ms: Math.min(Math.floor(visible), 86400000),
      active_ms: Math.min(Math.floor(active), 86400000), depth_pct: depth, scrolled,
      game_available: false, entry_domain: entry.domain, entry_channel: entry.channel,
    })
  }
  function scheduleReading() {
    if (timer !== undefined || active >= 10000 || !showing || engagedUntil <= last) return
    timer = window.setTimeout(() => {
      timer = undefined
      tick()
      if (active >= 10000) snapshot()
      // Browser timers can fire just short of the threshold. Recheck only while engaged.
      else scheduleReading()
    }, Math.max(10, Math.ceil(10000 - active)))
  }
  function interact() {
    if (!current || !showing) return
    // A loading or failed detail should not qualify as a read. Never inspect text or inputs.
    const content = '.en-body, .project-hero, .reading-column, .signal-hero, .matrix-detail .cell-card, .dataset-table'
    if (!document.querySelector('#main-content :is(' + content + ')')) return
    tick()
    engagedUntil = last + 15000
    scheduleReading()
  }
  function measure() {
    const height = document.documentElement.scrollHeight
    if (height > 0) depth = Math.max(depth, Math.min(100, Math.round(100 * (scrollY + innerHeight) / height)))
  }
  for (const type of ['pointerdown', 'keydown', 'wheel', 'touchstart']) {
    window.addEventListener(type, interact, options)
  }
  window.addEventListener('scroll', () => {
    if (current && showing) {
      scrolled = true
      if (!frame) frame = requestAnimationFrame(() => { frame = 0; measure() })
    }
  }, options)
  document.addEventListener('visibilitychange', () => {
    tick()
    showing = !document.hidden
    engagedUntil = 0
    if (!showing) snapshot()
  }, options)
  return {
    enter(page: Page | undefined) {
      snapshot()
      cancelAnimationFrame(frame)
      frame = 0
      clearTimeout(timer)
      timer = undefined
      previous = current
      current = page
      if (!page) return
      pageId = crypto.randomUUID()
      seq = visible = active = depth = engagedUntil = 0
      scrolled = false
      showing = !document.hidden
      last = performance.now()
      client.page({ ...context(), ...sample, page_id: pageId })
      snapshot()
    },
    download() {
      if (current) client.track('download_clicked', { ...sample, artifact_type: 'projects_csv', channel: 'directory' })
    },
    outbound(url: string, category: 'project' | 'evidence' | 'author' | 'directory') {
      const domain = outboundDomain(url)
      if (current && domain) client.track('outbound_link_clicked', {
        ...sample, target_domain: domain, link_category: category,
      })
    },
    stop() {
      client.setConsent('withdrawn')
      listeners.abort()
      cancelAnimationFrame(frame)
      clearTimeout(timer)
      client.disable()
    },
  }
}
