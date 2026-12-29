import type { ServingProject } from '@/types/serving'

// Keep the API's ASCII word edges; a Chinese character can abut a Latin acronym.
function literal(query: string) {
  const q = query.trim()
  const left = /^[a-z0-9]/i.test(q) ? '(?<![a-z0-9])' : ''
  const right = /[a-z0-9]$/i.test(q) ? '(?![a-z0-9])' : ''
  return new RegExp(left + q.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + right, 'i')
}

export function mentionFilter(query: string) {
  const pattern = literal(query)
  return (row: ServingProject) => pattern.test(row.project_name) || pattern.test(row.one_sentence)
}

// Return original text fragments, never HTML derived from a query or a name.
export function mentionExcerpt(row: ServingProject, query: string) {
  if (!query.trim()) return
  const pattern = literal(query)
  for (const field of ['project_name', 'one_sentence'] as const) {
    const value = row[field]
    if (!value) continue
    const match = pattern.exec(value)
    if (!match) continue
    const before = Array.from(value.slice(0, match.index))
    const after = Array.from(value.slice(match.index + match[0].length))
    return {
      name: field === 'project_name', hit: match[0],
      before: (before.length > 24 ? '…' : '') + before.slice(-24).join(''),
      after: after.slice(0, 32).join('') + (after.length > 32 ? '…' : ''),
    }
  }
}
