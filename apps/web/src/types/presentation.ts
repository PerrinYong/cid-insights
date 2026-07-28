export type EvidenceState = 'verified' | 'code' | 'inference' | 'editorial'
export type AnalysisState = 'verified' | 'review' | 'pending'

export interface OverviewMetric {
  label: string
  value: string
  context: string
  tone: 'ink' | 'blue' | 'gold'
}

export interface ProjectSummary {
  id: string
  name: string
  summary: string
  whyItMatters: string
  domain: string
  form: string
  aiRole: string
  status: string
  analysisState: AnalysisState
  collectedOn: string
  mechanisms: string[]
  takeaways: string[]
  evidenceCount: number
  inferenceCount: number
}

export interface ReportSummary {
  type: '日报' | '周报' | '月报' | '专题'
  title: string
  description: string
  period: string
  status: string
}
