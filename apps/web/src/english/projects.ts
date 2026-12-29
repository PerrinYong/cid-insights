import type { ProjectCatalogPayload, ProjectDetailPayload, ProjectReferencePayload, ProjectPagePayload, ServingProject } from '@/types/serving'
import { filterProjects, searchableProjectText, sortProjects, type ProjectFilters, type ProjectSort } from '@/projects/project-explorer'
import { filtered, missing, type Query } from '@/seo/pages'
import type { ReadDocument } from '@/seo/render'
import { catalogEn, label, page, terms } from './catalog'
import { introduction } from './introductions'
import { mentionExcerpt } from '@/projects/mention'
import { baseFilters, scopeParams } from '@/projects/groups'
import { card, esc, external, facts, grid, link, original, pager, paragraph, required, section, single } from './html'

function compareButton(id: string, name: string) {
  return '<button type="button" data-compare="' + esc(id) + '" data-name="' + esc(name) + '" aria-pressed="false">Compare</button>'
}

export function projectCard(row: ServingProject, search?: string) {
  const approved = row.analysis_status === 'approved'
  const brief = approved && introduction(row.project_id, row.one_sentence)
  const text = brief || (approved ? [label(row.primary_jtbd), terms(row.user_tags), terms(row.product_forms),
    terms(row.technology_tags)].filter(x => x !== 'Unknown').join(' · ') : label(row.analysis_status))
  const kicker = [approved && label(row.primary_domain), row.developer_name, row.status !== 'active' && label(row.status)].filter(Boolean).join(' · ')
  if (search === undefined) return card('/projects/' + row.project_id, row.project_name, text, kicker)
  const excerpt = mentionExcerpt(row, search)
  const evidence = excerpt ? '<p>' + (excerpt.name ? 'Name mentions' : 'Chinese summary mentions') + ' · ' +
    (excerpt.name ? '' : '<span lang="zh-CN">') + esc(excerpt.before) + '<mark>' + esc(excerpt.hit) +
    '</mark>' + esc(excerpt.after) + (excerpt.name ? '' : '</span>') + '</p>' : ''
  return '<article><small>' + esc(kicker) + '</small><h3>' + link('/projects/' + row.project_id, row.project_name) +
    '</h3>' + evidence + paragraph(text) + compareButton(row.project_id, row.project_name) + '</article>'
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
  const mention = single(query, 'match') === 'mention'
  const scope = '<select name="match" aria-label="Search scope"><option value="">All content</option>' +
    '<option value="mention"' + (mention ? ' selected' : '') + '>Name and Chinese summary</option></select>'
  return '<form role="search" method="get" action="' + esc(import.meta.env.BASE_URL + 'en/projects') + '"><div class="directory-search"><input type="search" aria-label="Search projects" name="q" placeholder="' +
    (mention ? 'Find an explicit mention' : 'Project, maker or technology') + '" value="' + esc(single(query, 'q')) +
    '">' + scope + '<button type="submit">Search</button>' + link('/projects', 'Reset') + '</div>' +
    '<p class="mention-note">A mention in the name or original Chinese summary does not confirm support. Check the project documentation.</p><div>' +
    controls.slice(0, 4).join('') + '</div><details' + (entries.slice(4).some(([key]) => single(query, key)) ? ' open' : '') +
    '><summary>More filters and sorting</summary><div>' + controls.slice(4).join('') + '</div></details></form>'
}

export function directoryQuery(query: Query) {
  const get = (k: string) => single(query, k)
  const filters: ProjectFilters = {
    ...scopeParams(query),
    match: get('match') === 'mention' ? 'mention' : undefined,
    search: get('q'), analysis: (get('analysis') || 'all') as ProjectFilters['analysis'], domain: get('domain'),
    user: get('user'), jtbd: get('jtbd'), productForm: get('form'), aiRole: get('ai'), status: get('status'),
    sourceBoard: get('source'), deliveryMode: get('delivery'), capability: get('capability'), technology: get('technology'),
    humanNeed: get('need'), technicalDomain: get('technicalDomain'), pricingModel: get('pricing'),
    monetizationStatus: get('monetization'), openSource: get('openSource'),
  }
  const order = get('sort')
  const sort: ProjectSort = order === 'name_asc' || order === 'name_desc' || order === 'collected_asc'
    ? order : 'collected_desc'
  return { filters, sort }
}

export function matchingProjects(query: Query, projects: ServingProject[]) {
  const { filters, sort } = directoryQuery(query)
  const matches = filterProjects(projects, baseFilters(filters), item => searchableProjectText(item) + ' ' +
    (introduction(item.project_id, item.one_sentence) + ' ' + terms([item.primary_domain || '', ...item.user_tags,
      ...item.technology_tags, ...item.capability_tags, ...item.product_forms])).toLowerCase())
  return sortProjects(matches, sort)
}

export async function directory(query: Query, n: number, read: ReadDocument, search?: (n: number) => Promise<ProjectPagePayload>) {
  const path = '/projects'
  const page = catalogEn[path]
  const index = await required<ProjectCatalogPayload>(read, 'projects/index')
  if (n > index.page_count) return { page: missing, body: '' }
  const form = searchForm(index, query)
  let rows: ServingProject[]
  let total = index.total
  if (filtered(path, query)) {
    if (!search) return { page, body: form + paragraph('Enable JavaScript to search the full directory.') }
    const result = await search(n)
    total = result.total
    rows = result.projects
  } else {
    const data = await required<ProjectPagePayload>(read, 'projects/pages/' + String(n).padStart(3, '0'))
    if (data.page !== n || data.total !== total || !data.projects.length) throw new Error('Incomplete page')
    rows = data.projects
  }
  const last = Math.max(1, Math.ceil(total / index.page_size))
  const term = single(query, 'match') === 'mention' ? single(query, 'q') : ''
  const content = rows.length ? section(total + (total === 1 ? ' project' : ' projects'), grid(rows.map(row => projectCard(row, term)))) :
    paragraph('No projects on this page. Try a broader search or reset the filters.')
  return { page, body: form + content + pager(path, query, n, last) }
}

export async function project(id: string, read: ReadDocument) {
  const [data, { reviewedProfile }] = await Promise.all([
    read<ProjectDetailPayload>('projects/' + id), import('./profiles'),
  ])
  if (!data) {
    const refs = await required<ProjectReferencePayload>(read, 'project-reference/' + id)
    if (refs.projects.some(p => p.project_id === id)) throw new Error('Project detail missing')
    return { page: missing, body: '' }
  }
  const p = data.project
  if (p.project_id !== id) throw new Error('Wrong project')
  const a = p.analysis_status === 'approved' && p.latest_analysis
  const title = [p.project_name, p.developer_name, label(p.status)].join(' · ')
  const profile = reviewedProfile(p)
  const summary = a ? introduction(id, a.editorial.one_sentence) ||
    [label(a.taxonomy.primary_domain), label(a.taxonomy.primary_jtbd), terms(a.product_model.product_forms)].join(' · ')
    : 'This listing has no current approved analysis.'
  let body = facts([['Developer', p.developer_name], ['Listed on', p.first_collected_on || 'Unknown'], ['Directory status', label(p.status)]])
  body += '<nav>' + (p.primary_link_health?.status === 'unsafe' || p.status === 'closed' ? '' : external(p.primary_url, 'Project website')) +
    original('/projects/' + id, 'Read the original analysis in Chinese') + compareButton(id, p.project_name) + '</nav>'
  if (a) {
    const t = a.taxonomy
    const b = a.business_and_technology
    body += section('Who it serves and what it does', facts([
      ['Audience', terms(t.user_tags)], ['Main task', label(t.primary_jtbd)], ['User needs', terms(t.human_need_tags)],
      ['Features', terms(t.capability_tags)], ['Product formats', terms(a.product_model.product_forms)],
      ['Delivery', terms(a.product_model.delivery_mode)], ['Commercial status', label(b.commercial_model?.monetization_status)],
      ['Open source', label(b.open_source)], ['Role of AI', label(a.product_model.ai_role)],
    ]))
    if (profile) {
      body += section('How it works', paragraph(profile.workflow)) +
        section('Implementation and data handling', paragraph(profile.technology)) +
        section('Costs and limits', paragraph(profile.limit))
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
  const paired = profile?.index === true
  return { page: { ...page(p.project_name, summary, profile?.title || title, !paired), bilingual: paired }, body }
}
