import { describe, expect, it } from 'vitest'

import type { ServingProject } from '@/data/serving'
import {
  filterProjects,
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
}

describe('project explorer', () => {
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
