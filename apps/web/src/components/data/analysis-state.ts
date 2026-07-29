import type { AnalysisState } from '@/types/presentation'

export const analysisStateLabels: Record<AnalysisState, string> = {
  verified: '已验证',
  review: '待复核',
  pending: '待分析',
}
