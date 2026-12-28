import { describe, expect, it, vi } from 'vitest'
import { createWebAnalytics, type FormamiTracker } from '@seetheforest/formami-sdk/web'
import { allowedOrigin, attribution, consentKey, outboundDomain, publicPage, readConsent } from './policy'

const options = {
  endpoint: 'https://analytics.example.invalid', hostname: 'localhost',
  websiteId: 'fb4cf248-c3f2-4095-b020-f0337ba47c21', environment: 'test',
  product: 'cid-insights', surface: 'web', productVersion: '1.0',
}
const csv = { artifact_type: 'projects_csv', channel: 'directory' }

describe('anonymous reading policy', () => {
  it('isolates staging and the exact production origin', () => {
    for (const address of ['http://localhost:43971', 'http://127.0.0.1', 'https://cidinsight.cn',
      'http://cidinsight.cn', 'https://cidinsight.cn:8080', 'https://cidinsight.cn.invalid']) {
      expect(allowedOrigin('production', new URL(address))).toBe(address === 'https://cidinsight.cn')
      expect(allowedOrigin('staging', new URL(address))).toBe(address.includes('localhost') || address.includes('127.0.0.1'))
    }
  })
  it('defaults only missing preferences to automatic, retaining prior opt-outs', () => {
    expect(readConsent({ getItem: key => key === consentKey ? 'granted' : null })).toBe('granted')
    expect(readConsent({ getItem: () => null })).toBe('automatic')
    for (const state of ['denied', 'withdrawn']) expect(readConsent({ getItem: () => state })).toBe(state)
    expect(readConsent({ getItem: () => 'invalid' })).toBe('unknown')
    expect(readConsent({ getItem() { throw Error() } })).toBe('unknown')
  })
  it('accepts only public route keys and bounded attribution', () => {
    expect(publicPage('project', true)?.path).toBe('/en/projects/detail')
    for (const value of ['admin-login', 'not-found', 'constructor', '/projects/123', undefined])
      expect(publicPage(value, false)).toBeUndefined()
    expect(attribution('https://www.google.com/private?q=secret#key', 'raw').channel).toBe('organic')
    expect(attribution('https://sensitive.invalid/q', 'email')).toEqual({ channel: 'email', domain: 'unknown', referrer: '' })
    expect(outboundDomain('https://github.com.tracker.invalid')).toBeUndefined()
    expect(outboundDomain('https://github.com/a/b?q=123')).toBe('github.com')
  })
  it('enforces consent, schema, sensitive values and terminal close with the released SDK', () => {
    const sdk = createWebAnalytics(options)
    expect(sdk.track('download_clicked', csv).code).toBe('consent_not_granted')
    sdk.setConsent('granted')
    expect(sdk.track('download_clicked', csv).accepted).toBe(true)
    expect(sdk.track('my_event').code).toBe('unregistered_event')
    expect(sdk.track('download_clicked').code).toBe('missing_property')
    expect(sdk.track('download_clicked', { ...csv, raw: 1 }).code).toBe('unknown_property')
    for (const value of ['user@example.org', 'Bearer sample', '/home/private', 'C:\\Users\\a']) {
      expect(sdk.track('download_clicked', { ...csv, channel: value }).accepted).toBe(false)
    }
    sdk.setConsent('withdrawn')
    expect(sdk.page().accepted).toBe(false)
    sdk.disable()
    sdk.disable()
    expect(sdk.track('download_clicked', csv).code).toBe('disabled')
  })
  it('never enters storage, document or transport synchronously, bounds the queue and drops on revoke', async () => {
    const track = vi.fn(async () => { throw Error() })
    const tracker: FormamiTracker = { track, identify: vi.fn() }
    const diagnostic = vi.fn(() => { throw Error() })
    const sdk = createWebAnalytics({ ...options, tracker, initialConsent: 'granted', queueCapacity: 2, onDiagnostic: diagnostic })
    const read = vi.fn(() => { throw Error() })
    vi.stubGlobal('window', { get localStorage() { return read() } })
    vi.stubGlobal('document', { get title() { return read() } })
    try {
      sdk.page({ path: '/' })
      sdk.track('download_clicked', csv)
      sdk.track('download_clicked', csv)
      sdk.identify('')
      expect(read).not.toHaveBeenCalled()
      expect(track).not.toHaveBeenCalled()
      sdk.setConsent('denied')
      await Promise.resolve()
      expect(track).not.toHaveBeenCalled()
      expect(diagnostic).toHaveBeenCalledWith(expect.objectContaining({ code: 'queue_full' }))
      sdk.setConsent('granted')
      sdk.page()
      await sdk.flush()
      expect(track).toHaveBeenCalledTimes(1)
    } finally { vi.unstubAllGlobals() }
  })
})
