import type { ReadDocument } from '@/seo/render'
import { projectJumps, type Query } from '@/seo/pages'

// All text and attribute values from the release or a query pass through esc.
// Only the markup built here is interpreted as HTML by Vue and QuickJS.
export function esc(value: unknown) {
  return String(value ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;')
}
export function link(path: string, title: string) {
  return '<a href="' + esc(import.meta.env.BASE_URL + 'en' + path) + '">' + esc(title) + '</a>'
}
export function original(path: string, title: string) {
  return '<a href="' + esc(import.meta.env.BASE_URL + path.slice(1)) + '">' + esc(title) + ' ↗</a>'
}
export function external(url: string, title: string) {
  return /^https?:\/\/[^\s/]+/i.test(url)
    ? '<a rel="noreferrer" href="' + esc(url) + '">' + esc(title) + ' ↗</a>' : ''
}
export function paragraph(text: string) {
  return '<p>' + esc(text) + '</p>'
}
export function section(title: string, content: string) {
  return content ? '<section><h2>' + esc(title) + '</h2>' + content + '</section>' : ''
}
export function card(path: string, title: string, detail: string, kicker = '') {
  return '<article>' + (kicker ? '<small>' + esc(kicker) + '</small>' : '') +
    '<h3>' + link(path, title) + '</h3>' + paragraph(detail) + '</article>'
}
export function grid(cards: string[]) {
  return cards.length ? '<div class="en-grid">' + cards.join('') + '</div>' : ''
}
export function facts(items: [string, string | number][]) {
  return '<dl>' + items.map(([name, value]) => '<div><dt>' + esc(name) + '</dt><dd>' +
    esc(value) + '</dd></div>').join('') + '</dl>'
}
export function percent(value: number) {
  return (value * 100).toFixed(1) + '%'
}
export function single(query: Query, key: string) {
  const value = query[key]
  return typeof value === 'string' ? value : ''
}
export function pager(path: string, query: Query, n: number, last: number) {
  if (last < 2) return ''
  const params = Object.keys(query).filter(k => k !== 'page' && single(query, k))
    .map(k => encodeURIComponent(k) + '=' + encodeURIComponent(single(query, k)))
  function jump(num: number, text: string) {
    const args = num === 1 ? params : params.concat('page=' + num)
    return link(path + (args.length ? '?' + args.join('&') : ''), text)
  }
  const shortcuts = path === '/projects' && !params.length && n === 1 && last > 10
    ? '<details><summary>Jump to page</summary>' + projectJumps(n, last).map(num => jump(num, String(num))).join(' ') + '</details>' : ''
  return '<nav class="en-pager" aria-label="Pagination">' + (n > 2 ? jump(1, 'First') : '') +
    (n > 1 ? jump(n - 1, 'Previous') : '') + ' Page ' + n + ' of ' + last + ' ' +
    (n < last ? jump(n + 1, 'Next') : '') + (n + 1 < last ? jump(last, 'Last') : '') + shortcuts + '</nav>'
}
export async function required<T>(read: ReadDocument, name: string) {
  const result = await read<T>(name)
  if (!result) throw new Error('Incomplete public edition')
  return result
}
