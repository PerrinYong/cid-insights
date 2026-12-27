import { edition } from '@/english/editions'
import type { MacroReport } from '@/types/serving'
import { reportTopic } from './report-topics'
import { page } from './pages'

export function reportPage(report: MacroReport) {
  const period = report.report_type === 'monthly' ? report.period_start.slice(0, 7) + ' 月报' : '独立开发者研究'
  const topic = reportTopic(report, report.data_version)
  const result = page(report.title, topic || report.title + '｜' + period, report.executive_summary,
    report.report_type === 'weekly' || report.validation_status !== 'validated' || !report.executive_summary.trim())
  return { ...result, topic, bilingual: !!edition(report) }
}
