import { reviewedProfile } from '@/english/profiles'
import type { ProjectDetailPayload } from '@/types/serving'
import { page } from './pages'

export function projectPage(project: ProjectDetailPayload['project']) {
  const editorial = project.latest_analysis?.editorial
  const name = project.project_name
  const approved = project.analysis_status === 'approved' && !!editorial?.one_sentence?.trim()
  const host = project.primary_url.match(/^https?:\/\/([^/?#:@\s]+)/i)?.[1]
  const source = host === 'github.com' ? 'GitHub' : ''
  const context = [project.developer_name || host, source].filter(Boolean).join(' · ')
  const scope = project.status === 'closed' ? '已关闭项目回顾'
    : project.status === 'developing' ? '开发中项目介绍'
    : approved ? '产品与技术分析' : '项目简介'
  const result = page(name, [name, context, scope].filter(Boolean).join('｜'),
    editorial?.one_sentence || project.source_records[0]?.project_description || name, !approved)
  return { ...result, bilingual: reviewedProfile(project)?.index === true }
}
