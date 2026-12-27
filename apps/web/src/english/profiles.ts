import type { ProjectDetailPayload } from '@/types/serving'
import { fingerprint } from './fingerprint'
import entries from './profiles.json'

interface Profile {
  fingerprint: number
  index?: boolean
  title: string
  workflow: string
  technology: string
  limit: string
}

const profiles: Record<string, Profile> = entries

export function reviewedProfile(p: ProjectDetailPayload['project']) {
  const entry = profiles[p.project_id]
  const a = p.latest_analysis
  const sources = p.evidence?.evidence
  if (!entry || !a || p.analysis_status !== 'approved' || !a.editorial.one_sentence?.trim() ||
      p.primary_link_health?.status === 'unsafe' || !sources?.length || p.evidence?.project_id !== p.project_id ||
      ![entry.title, entry.workflow, entry.technology, entry.limit].every(value => value?.trim())) return
  const fields = [p.project_name, p.status, p.primary_url, a.analysis_id, a.editorial.one_sentence,
    a.editorial.short_summary, sources.map(e => [e.source_type, e.source_url, e.excerpt])]
  if (entry.fingerprint === fingerprint(JSON.stringify(fields))) return entry
}
