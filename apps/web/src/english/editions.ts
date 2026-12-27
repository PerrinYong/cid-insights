import entries from './introductions.json'
import translations from './reports.json'
import type { MacroReport } from '@/types/serving'

// Translations belong to the public edition. Never apply old copy after the source changes.
const introductions: Record<string, (string | number)[]> = entries

export function introduction(id: string, source?: string) {
  const entry = introductions[id]
  if (!entry || !source) return ''
  return fingerprint(source) === entry[0] ? String(entry[1]) : ''
}

// Detect changed editorial text, including non-BMP characters, in both runtimes.
export function fingerprint(source: string) {
  let value = 0
  for (const char of source) value = (value * 31 + char.codePointAt(0)!) >>> 0
  return value
}

interface Edition {
  generated: string
  heading: string
  title: string
  summary: string
  limitation: string
  fingerprint: number
  findings: Record<string, { fingerprint: number; text: string }>
}

export const claimGroups = ['business_findings', 'technology_findings', 'social_findings',
  'cross_perspective_findings', 'watch_signals', 'counterevidence'] as const

const reports: Record<string, Edition> = translations

export function edition(report: MacroReport) {
  const entry = reports[report.report_id]
  if (!entry || entry.generated !== report.generated_at || report.validation_status !== 'validated' ||
      !report.executive_summary.trim() || report.report_type === 'weekly') return undefined
  if (fingerprint(JSON.stringify([report.title, report.executive_summary, report.period_start,
    report.period_end, report.limitations])) !== entry.fingerprint) return undefined
  const seen = new Set<string>()
  for (const key of claimGroups) {
    for (const claim of report[key]) {
      const finding = entry.findings[claim.claim_id]
      if (!finding?.text?.trim() || seen.has(claim.claim_id)) return undefined
      const source = [key, claim.headline, claim.statement, claim.caveats, claim.project_ids, claim.limitations]
      if (finding.fingerprint !== fingerprint(JSON.stringify(source))) return undefined
      seen.add(claim.claim_id)
    }
  }
  return seen.size === Object.keys(entry.findings).length ? entry : undefined
}

export function hasTranslation(id: string) {
  return Object.prototype.hasOwnProperty.call(reports, id)
}
