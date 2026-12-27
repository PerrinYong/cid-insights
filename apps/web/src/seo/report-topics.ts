import { fingerprint } from '@/english/fingerprint'
import type { MacroReport } from '@/types/serving'

type Header = Pick<MacroReport, 'report_id' | 'report_type' | 'title' | 'executive_summary'
  | 'period_start' | 'period_end' | 'generated_at'>

// Use only fields present in both the public index and the detail document.
const topics: Record<string, [number, string]> = {
  'macro-report-26e58c4aad9d7b863620': [1364519082, '创作者工具工作流｜生成之后，配音团队怎样核对补录？'],
  'macro-report-d23b16cdc783704769aa': [3316010083, '独立开发项目效率需求变化｜收录扩张时，哪些需求的占比上升了？'],
  'macro-report-1547e1091275e49470d6': [1450365455, '独立开发项目内容创作趋势｜为什么按产品类别会漏看媒体处理能力？'],
  'macro-report-5515b7e0871d6f5eac56': [237809763, '2026年11月独立开发者月报｜生成工具增多，发布工具跟上了吗？'],
}

export function reportTopic(report: Header, version: string) {
  const entry = topics[report.report_id]
  if (!entry || version !== 'data-5967e3a000c356516a17') return ''
  const source = [report.report_type, report.title, report.executive_summary,
    report.period_start, report.period_end, report.generated_at]
  if (fingerprint(JSON.stringify(source)) !== entry[0]) return ''
  if (report.report_type === 'monthly') return entry[1]
  return entry[1] + '（' + report.period_start.slice(0, 7) + ' 至 ' + report.period_end.slice(0, 7) + '）'
}
