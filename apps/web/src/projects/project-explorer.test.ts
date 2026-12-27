import { describe, expect, it } from 'vitest'

import type { ServingProject } from '@/data/serving'
import {
  filterProjects,
  matchingUsageContexts,
  sortProjects,
  type ProjectFilters,
} from './project-explorer'

function project(
  projectName: string,
  overrides: Partial<ServingProject> = {},
): ServingProject {
  return {
    project_id: `project-${projectName}`,
    project_name: projectName,
    developer_name: 'Developer',
    primary_url: 'https://example.com',
    status: 'active',
    collected_on: '2026-07-01',
    source_boards: ['general'],
    one_sentence: 'Example project',
    analysis_status: 'approved',
    primary_domain: 'productivity',
    primary_jtbd: 'manage_tasks',
    user_tags: ['general_users'],
    usage_contexts: ['during_workday'],
    product_forms: ['web'],
    ai_role: 'none',
    delivery_modes: ['cloud'],
    technology_tags: ['typescript'],
    capability_tags: ['automation'],
    key_takeaways: [],
    evidence_count: 1,
    inference_count: 0,
    ...overrides,
  }
}

const defaultFilters: ProjectFilters = {
  search: '',
  analysis: 'all',
  domain: '',
  user: '',
  jtbd: '',
  productForm: '',
  aiRole: '',
  status: '',
  sourceBoard: '',
  deliveryMode: '',
      capability: '',
      technology: '',
      humanNeed: '',
      technicalDomain: '',
      pricingModel: '',
      monetizationStatus: '',
      openSource: '',
}

describe('project explorer', () => {
  it('matches displayed Chinese labels as well as the original taxonomy values', () => {
    const items = [project('A'), project('B', { primary_domain: 'education', status: 'developing' })]
    for (const search of ['效率工具', 'productivity', '已上线']) {
      expect(filterProjects(items, { ...defaultFilters, search })).toEqual([items[0]])
    }
  })

  it('combines source, status, delivery, capability and technology filters', () => {
    const projects = [
      project('Local tool', {
        status: 'developing',
        source_boards: ['developer'],
        delivery_modes: ['local_first'],
        capability_tags: ['speech_to_text'],
        technology_tags: ['tauri'],
      }),
      project('Cloud tool'),
    ]

    expect(
      filterProjects(projects, {
        ...defaultFilters,
        status: 'developing',
        sourceBoard: 'developer',
        deliveryMode: 'local_first',
        capability: 'speech_to_text',
        technology: 'tauri',
      }).map((item) => item.project_name),
    ).toEqual(['Local tool'])
  })

  it('searches descriptive usage contexts without treating them as controlled filters', () => {
    const projects = [
      project('Birthday gift', {
        usage_contexts: ['为家人制作生日礼物'],
      }),
      project('Task manager'),
    ]

    expect(
      filterProjects(projects, {
        ...defaultFilters,
        search: '生日礼物',
      }).map((item) => item.project_name),
    ).toEqual(['Birthday gift'])
    expect(matchingUsageContexts(projects[0]!, '生日礼物')).toEqual([
      '为家人制作生日礼物',
    ])
    expect(matchingUsageContexts(projects[0]!, 'Birthday gift')).toEqual([])
  })

  it('sorts collection dates deterministically and keeps unknown dates last', () => {
    const projects = [
      project('B', { collected_on: '2026-07-02' }),
      project('C', { collected_on: null }),
      project('A', { collected_on: '2026-07-02' }),
      project('Old', { collected_on: '2026-06-01' }),
    ]

    expect(sortProjects(projects, 'collected_desc').map((item) => item.project_name)).toEqual([
      'A',
      'B',
      'Old',
      'C',
    ])
    expect(sortProjects(projects, 'collected_asc').map((item) => item.project_name)).toEqual([
      'Old',
      'A',
      'B',
      'C',
    ])
  })

  it('sorts Chinese project names with a stable project id tie-breaker', () => {
    const projects = [
      project('薪跳', { project_id: 'project-b' }),
      project('OpenTypeless'),
      project('薪跳', { project_id: 'project-a' }),
    ]

    expect(sortProjects(projects, 'name_asc').map((item) => item.project_id)).toEqual([
      'project-a',
      'project-b',
      'project-OpenTypeless',
    ])
  })
})
