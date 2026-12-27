import type { ProjectCatalogPayload, ProjectDetailPayload, ProjectReferencePayload, ProjectPagePayload, ServingProject } from '@/types/serving'
import { filterProjects, searchableProjectText, sortProjects, type ProjectFilters, type ProjectSort } from '@/projects/project-explorer'
import { filtered, missing, type Query } from '@/seo/pages'
import type { ReadDocument } from '@/seo/render'
import { catalogEn, label, page, terms } from './catalog'
import { introduction } from './editions'
import { card, esc, external, facts, grid, link, original, pager, paragraph, required, section, single } from './html'

// More detailed translations depend on the full approved analysis, not just the catalog line.
const profiles: Record<string, [string, string]> = {
  'analysis-0c1446ab737b1cbd13cb-20261227-072719': [
    'The December 26 listing suggests searching for 小猫地图 in WeChat. A map entry preserves the location of a chance encounter, while a pet profile can hold a continuing record of life with one cat. The community feed gives owners a place to share updates.',
    'The project site could not be reached during review. The WeChat search and features were not independently verified. The listing does not say whether a map entry can be linked to an existing profile.',
  ],
  'analysis-0d87980994c148308f7c-20261227T072808': [
    'Explore 22 Chinese joints, a 14-piece stool and a 30-piece chair on a phone or computer. The chair comes apart in 21 steps. When a part sticks, the viewer highlights the obstruction. Move the cutting plane to inspect the fit or download a 3MF print layout.',
    'The stool and chair require a 210 mm print bed, and the curved armrest needs supports. The author checked that the files could be sliced. The fit of the physical parts still needs testing.',
  ],
  'analysis-2a810d11fe4025cd15e0-20261227T075835Z': [
    'The Windows and Mac listing describes support for 13 platforms, including Douyin, Xiaohongshu and Bilibili. A creator profile defines the initial archive. A subscription follows new posts, and spoken material can be transcribed.',
    'The listing describes free processing for individual posts and membership for batches. The website was unavailable during review. Current pricing, platform coverage, update delays and transcription terms remain unverified.',
  ],
}

export function projectCard(row: ServingProject) {
  const approved = row.analysis_status === 'approved'
  const brief = approved && introduction(row.project_id, row.one_sentence)
  const text = brief || (approved ? [label(row.primary_jtbd), terms(row.user_tags), terms(row.product_forms),
    terms(row.technology_tags)].filter(x => x !== 'Unknown').join(' · ') : label(row.analysis_status))
  return card('/projects/' + row.project_id, row.project_name, text,
    [approved && label(row.primary_domain), row.developer_name, row.status !== 'active' && label(row.status)].filter(Boolean).join(' · '))
}

function searchForm(index: ProjectCatalogPayload, query: Query) {
  const entries = [
    ['domain', 'primary_domain'], ['user', 'user'], ['form', 'product_form'], ['technology', 'technology'],
    ['status', 'status'], ['analysis', 'analysis'], ['jtbd', 'primary_jtbd'], ['ai', 'ai_role'],
    ['source', 'source_board'], ['delivery', 'delivery_mode'], ['capability', 'capability'],
    ['need', 'human_need'], ['technicalDomain', 'technical_domain'], ['pricing', 'pricing_model'],
    ['monetization', 'monetization_status'], ['openSource', 'open_source'], ['sort', 'sort'],
  ]
  const facets = { ...index.facets, status: ['active', 'developing', 'closed'],
    analysis: ['approved', 'not_analyzed', 'stale'], sort: ['collected_asc', 'name_asc', 'name_desc'] } as Record<string, string[]>
  const options: Record<string, string> = { collected_asc: 'Oldest first', name_asc: 'Name A–Z', name_desc: 'Name Z–A' }
  const controls = entries.map(([key, facet]) => {
    const current = single(query, key)
    const values = (facets[facet] ?? []).filter(v => facet !== 'pricing_model' || /^[a-z_]+$/.test(v))
    if (current && !values.includes(current)) values.push(current)
    return '<label>' + esc(label(facet)) + '<select name="' + key + '"><option value="">' +
      (key === 'sort' ? 'Newest first' : 'All') + '</option>' +
      values.map(v => '<option value="' + esc(v) + '"' + (v === current ? ' selected' : '') + '>' +
        esc(options[v] || label(v)) + '</option>').join('') + '</select></label>'
  })
  return '<form role="search" method="get" action="' + esc(import.meta.env.BASE_URL + 'en/projects') + '"><div><input type="search" aria-label="Search projects" name="q" placeholder="Project, maker or technology" value="' +
    esc(single(query, 'q')) + '"><button type="submit">Search</button>' + link('/projects', 'Reset') + '</div><div>' +
    controls.slice(0, 4).join('') + '</div><details' + (entries.slice(4).some(([key]) => single(query, key)) ? ' open' : '') +
    '><summary>More filters and sorting</summary><div>' + controls.slice(4).join('') + '</div></details></form>'
}

export function matchingProjects(query: Query, projects: ServingProject[]) {
  const get = (k: string) => single(query, k)
  const filters: ProjectFilters = {
    search: get('q'), analysis: (get('analysis') || 'all') as ProjectFilters['analysis'], domain: get('domain'),
    user: get('user'), jtbd: get('jtbd'), productForm: get('form'), aiRole: get('ai'), status: get('status'),
    sourceBoard: get('source'), deliveryMode: get('delivery'), capability: get('capability'), technology: get('technology'),
    humanNeed: get('need'), technicalDomain: get('technicalDomain'), pricingModel: get('pricing'),
    monetizationStatus: get('monetization'), openSource: get('openSource'),
  }
  const matches = filterProjects(projects, filters, item => searchableProjectText(item) + ' ' +
    (introduction(item.project_id, item.one_sentence) + ' ' + terms([item.primary_domain || '', ...item.user_tags,
      ...item.technology_tags, ...item.capability_tags, ...item.product_forms])).toLowerCase())
  return sortProjects(matches, (get('sort') || 'collected_desc') as ProjectSort)
}

export async function directory(query: Query, n: number, read: ReadDocument, search?: () => Promise<ServingProject[]>) {
  const path = '/projects'
  const page = catalogEn[path]
  const index = await required<ProjectCatalogPayload>(read, 'projects/index')
  if (n > index.page_count) return { page: missing, body: '' }
  const form = searchForm(index, query)
  let rows: ServingProject[]
  let total = index.total
  if (filtered(path, query)) {
    if (!search) return { page, body: form + paragraph('Enable JavaScript to search the full directory.') }
    const matches = matchingProjects(query, await search())
    total = matches.length
    rows = matches.slice((n - 1) * index.page_size, n * index.page_size)
  } else {
    const data = await required<ProjectPagePayload>(read, 'projects/pages/' + String(n).padStart(3, '0'))
    if (data.page !== n || data.total !== total || !data.projects.length) throw new Error('Incomplete page')
    rows = data.projects
  }
  const last = Math.max(1, Math.ceil(total / index.page_size))
  const content = rows.length ? section(total + (total === 1 ? ' project' : ' projects'), grid(rows.map(projectCard))) :
    paragraph('No projects on this page. Try a broader search or reset the filters.')
  return { page, body: form + content + pager(path, query, n, last) }
}

export async function project(id: string, read: ReadDocument) {
  const data = await read<ProjectDetailPayload>('projects/' + id)
  if (!data) {
    const refs = await required<ProjectReferencePayload>(read, 'projects/references')
    if (refs.projects.some(p => p.project_id === id)) throw new Error('Project detail missing')
    return { page: missing, body: '' }
  }
  const p = data.project
  if (p.project_id !== id) throw new Error('Wrong project')
  const a = p.analysis_status === 'approved' && p.latest_analysis
  const title = [p.project_name, p.developer_name, label(p.status)].join(' · ')
  const summary = a ? introduction(id, a.editorial.one_sentence) ||
    [label(a.taxonomy.primary_domain), label(a.taxonomy.primary_jtbd), terms(a.product_model.product_forms)].join(' · ')
    : 'This listing has no current approved analysis.'
  let body = facts([['Developer', p.developer_name], ['Listed on', p.first_collected_on || 'Unknown'], ['Directory status', label(p.status)]])
  body += '<nav>' + (p.primary_link_health?.status === 'unsafe' || p.status === 'closed' ? '' : external(p.primary_url, 'Project website')) +
    original('/projects/' + id, 'Read the original analysis in Chinese') + '</nav>'
  if (a) {
    const t = a.taxonomy
    const b = a.business_and_technology
    body += section('Who it serves and what it does', facts([
      ['Audience', terms(t.user_tags)], ['Main task', label(t.primary_jtbd)], ['User needs', terms(t.human_need_tags)],
      ['Features', terms(t.capability_tags)], ['Product formats', terms(a.product_model.product_forms)],
      ['Delivery', terms(a.product_model.delivery_mode)], ['Commercial status', label(b.commercial_model?.monetization_status)],
      ['Open source', label(b.open_source)], ['Role of AI', label(a.product_model.ai_role)],
    ]))
    const profile = profiles[a.analysis_id]
    if (profile && introduction(id, a.editorial.one_sentence)) {
      body += section('How it works', paragraph(profile[0])) + section('What to check', paragraph(profile[1]))
    }
    body += section('Technology', facts([['Technology areas', terms(t.technical_domain_tags)], ['Layers', terms(t.technical_layer_tags)],
      ['Stack tags', terms(t.technology_tags)]]) + paragraph('Stack tags can include inferences. Only explicitly documented technologies are listed below.') +
      paragraph(b.technology_facts.map(x => x.name).filter(x => !/[\u3400-\u9fff]/.test(x)).join(' · ') || 'No English technology names recorded.'))
    const sources = new Map<string, string>()
    for (const e of p.evidence?.evidence ?? []) {
      if (e.source_url === p.primary_url && p.primary_link_health?.status === 'unsafe') continue
      sources.set(e.source_url, external(e.source_url, label(e.source_type) + ' · ' + (e.source_url.split('/')[2] || '') + ' · ' + label(e.strength)))
    }
    body += section('Public sources', [...sources.values()].filter(Boolean).map(x => '<p>' + x + '</p>').join(''))
    body += section('Original project summary', '<details><summary>Show Chinese text</summary><div lang="zh-CN">' +
      paragraph(a.editorial.short_summary) + paragraph(a.editorial.why_it_matters) + '</div></details>')
  }
  body += section('Similar projects', (data.similar_projects || []).map(x =>
    '<p>' + link('/projects/' + x.similar_project_id, x.similar_project_name || 'Related project') + '</p>').join(''))
  // A structured English profile does not claim to be a full translation of the analysis.
  return { page: page(p.project_name, summary, title, true), body }
}
