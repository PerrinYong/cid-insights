import type { ConsentState } from '@seetheforest/formami-sdk/core'

export const consentKey = 'cid-insights:' + (__CID_FORMAMI__?.environment ?? 'off') + ':analytics:v1'

export function allowedOrigin(environment: 'production' | 'staging', url: Location | URL) {
  return environment === 'production'
    ? url.origin === 'https://cidinsight.cn'
    : ['localhost', '127.0.0.1'].includes(url.hostname)
}

export type AnalyticsPreference = ConsentState | 'automatic'

export function readConsent(storage: Pick<Storage, 'getItem'>): AnalyticsPreference {
  try {
    const value = storage.getItem(consentKey)
    if (value === null) return 'automatic'
    if (value === 'granted' || value === 'denied' || value === 'withdrawn') return value
  } catch { /* Storage is optional. */ }
  return 'unknown'
}

// Both editions use the same closed set of route names. Never use a URL or a document title.
const paths = new Map(Object.entries({
  overview: '/', about: '/about', projects: '/projects', project: '/projects/detail',
  reports: '/reports', 'macro-report': '/reports/detail', analytics: '/analytics',
  'analytics-overview': '/analytics/overview', 'analytics-monthly': '/analytics/monthly',
  trends: '/analytics/trends', 'signal-detail': '/analytics/trends/detail',
  relationships: '/analytics/relationships', associations: '/analytics/relationships/associations',
  'matrix-detail': '/analytics/relationships/matrix', 'chart-catalog': '/analytics/research/charts',
  'chart-dataset': '/analytics/research/chart-datasets/detail', 'research-catalog': '/analytics/research/catalog',
}))

export function publicPage(name: unknown, english: boolean) {
  if (typeof name !== 'string') return
  const path = paths.get(name)
  if (path) return { path: (english ? '/en' : '') + path, key: (english ? 'en:' : 'zh:') + name }
}

const sources = new Map(Object.entries({
  'www.google.com': 'organic', 'www.bing.com': 'organic', 'www.baidu.com': 'organic',
  'github.com': 'referral', 'perrinyong.com': 'referral', 'x.com': 'social',
  'cidinsight.cn': 'internal',
}))
export function attribution(referrer: string, medium: string | null) {
  let host = ''
  try {
    const url = new URL(referrer)
    if (url.protocol === 'https:' && sources.has(url.hostname)) host = url.hostname
  } catch { /* No usable referrer. */ }
  const campaign = new Map([['email', 'email'], ['cpc', 'paid'], ['paid', 'paid'],
    ['social', 'social'], ['organic', 'organic'], ['referral', 'referral']])
  return {
    channel: campaign.get(medium || '') || sources.get(host) || (referrer ? 'other' : 'unknown'),
    domain: host || 'unknown',
    referrer: host ? 'https://' + host : '',
  }
}

export function outboundDomain(url: string) {
  try {
    const target = new URL(url)
    if (target.protocol === 'https:' && ['github.com', 'perrinyong.com', 'apps.apple.com', 'play.google.com'].includes(target.hostname)) {
      return target.hostname
    }
  } catch { /* Unrecognized destinations are not recorded. */ }
}
