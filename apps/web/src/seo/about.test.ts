import { expect, it } from 'vitest'
import { resolveEnglish } from '@/english/resolve'
import { render, resolvePage } from './render'

it('serves both About pages without fetching a release or waiting for JavaScript', async () => {
  const base = 'https://cidinsight.cn'
  for (const english of [false, true]) {
    const prefix = english ? '/en' : ''
    const resolve = english ? resolveEnglish : resolvePage
    const result = await resolve('/about', {}, async () => { throw Error('Unexpected API read') })
    const shell = '<html lang="zh-CN"><head><title></title></head><div id="app"></div></html>'
    const { status, html } = render(shell, '/about', {}, base, result, undefined, english)
    expect(status).toBe(200)
    expect(html).toContain('rel="canonical" href="' + base + prefix + '/about"')
    expect(html).toContain('hreflang="zh-CN" href="' + base + '/about"')
    expect(html).toContain('hreflang="en" href="' + base + '/en/about"')
    expect(html).toContain('href="' + prefix + '/projects?q=' + encodeURIComponent('字幕') + '"')
    expect(html).toContain('href="https://github.com/1c7/chinese-independent-developer"')
    expect(html).toContain('href="https://github.com/PerrinYong"')
    expect(html).toContain('href="https://perrinyong.com/"')
  }
})
