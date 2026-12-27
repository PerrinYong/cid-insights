// Each edition has a real URL. Crossing editions reloads the document and its language.
const base = import.meta.env.BASE_URL
const pathname = window.location.pathname
export const english = pathname === base + 'en' || pathname.startsWith(base + 'en/')
export function switchUrl(fullPath: string) {
  return base + (english ? '' : 'en/') + fullPath.replace(/^\/+/, '')
}
