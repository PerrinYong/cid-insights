import { fingerprint } from './fingerprint'
import entries from './introductions.json'

// Translations belong to the public edition. Never apply old copy after the source changes.
const introductions: Record<string, (string | number)[]> = entries

export function introduction(id: string, source?: string) {
  const entry = introductions[id]
  if (!entry || !source) return ''
  return fingerprint(source) === entry[0] ? String(entry[1]) : ''
}
