import { ref, watch } from 'vue'

export interface Choice { id: string; name: string }
const key = 'cid-comparison'
export function rememberDirectory(path: string) {
  if (/^\/projects(?:\?|$)/.test(path)) {
    try { sessionStorage.setItem('cid-last-directory', path) } catch { /* optional */ }
  }
}
export function lastDirectory() {
  try {
    const value = sessionStorage.getItem('cid-last-directory')
    if (value && /^\/projects(?:\?|$)/.test(value)) return value
  } catch { /* optional */ }
  return '/projects'
}
export const validProject = (id: unknown): id is string => typeof id === 'string' && /^project-[0-9a-f]{20}$/.test(id)
export function comparisonIds(value: unknown) {
  if (typeof value !== 'string' || value.length > 256) return []
  return [...new Set(value.split(',').filter(validProject))].slice(0, 3)
}

function restore(): Choice[] {
  try {
    const saved: Choice[] = JSON.parse(sessionStorage.getItem(key) || '[]')
    return saved.filter((p, i) => validProject(p.id) && typeof p.name === 'string' &&
      saved.findIndex(other => other.id === p.id) === i).slice(0, 3)
  } catch { return [] }
}

export const choices = ref(restore())
watch(choices, items => {
  try { sessionStorage.setItem(key, JSON.stringify(items)) } catch { /* In-memory selection still works. */ }
}, { flush: 'sync' })
export const chosen = (id: string) => choices.value.some(p => p.id === id)
export const compareTo = (items: Choice[]) => ({ path: '/projects/compare', query: { ids: items.map(p => p.id).join(',') } })
export function toggleChoice(id: string, name: string) {
  if (!validProject(id)) return
  if (chosen(id)) choices.value = choices.value.filter(p => p.id !== id)
  else if (choices.value.length < 3) choices.value = [...choices.value, { id, name }]
}
