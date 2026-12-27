import { filtered, pagination, type Query } from './pages'

const routes: Record<string, [string, ...string[]]> = {
  '/': ['Overview', 'overview'],
  '/analytics': ['Insights', 'overview'],
  '/analytics/overview': ['AnalyticsOverview', 'overview'],
  '/analytics/monthly': ['MonthlyObservation', 'overview'],
  '/analytics/trends': ['Trends', 'analytics/signals/index'],
  '/analytics/relationships': ['Landscape', 'analytics/matrices/index'],
  '/analytics/relationships/associations': ['Associations', 'analytics/associations/index'],
  '/analytics/research/charts': ['ChartCatalog', 'analytics/charts/index'],
  '/reports': ['Reports', 'macro-reports/index'],
}

// Only successful public pages call this function. Never turn arbitrary query text into a URL.
function entry(path: string, args: Query, english: boolean): [string, ...string[]] | undefined {
  if (path === '/projects') {
    const n = pagination(path, args)
    const files: [string, ...string[]] = ['Projects', '@projects/catalog']
    if (n && !filtered(path, args)) files.push('projects/pages/' + String(n).padStart(3, '0'))
    return files
  }
  if (!english && path === '/analytics/trends')
    return ['Trends', 'analytics/trends', 'overview', 'analytics/signals/index']
  if (!english && path === '/analytics/relationships')
    return ['Landscape', 'analytics/landscape', 'analytics/matrices/index', 'analytics/associations/index', 'overview']
  if (Object.prototype.hasOwnProperty.call(routes, path)) return routes[path]
  const id = path.split('/').pop()
  if (!id || !/^[a-zA-Z0-9_-]{1,128}$/.test(id)) return
  if (path === '/projects/' + id && id.startsWith('project-')) return ['Project', 'projects/' + id]
  if (path === '/reports/' + id && id.startsWith('macro-report-'))
    return ['MacroReport', 'macro-reports/' + id, 'macro-reports/index']
  if (path === '/analytics/trends/' + id && id.startsWith('insight-'))
    return english ? ['SignalDetail', 'analytics/signals/index', 'analytics/signals/' + id]
      : ['SignalDetail', 'analytics/signals/' + id]
  const number = Number(args.page ?? 1)
  const table = (group: string, index: string): [string, ...string[]] => {
    const files: [string, ...string[]] = ['English', index]
    if (Number.isSafeInteger(number) && number > 0 && number <= 999999)
      files.push('@research-pages/' + group + '/' + id + '/' + number)
    return files
  }
  if (path === '/analytics/relationships/' + id)
    return english ? table('matrices', 'analytics/matrices/index') : ['MatrixDetail', 'analytics/matrices/index']
  if (path === '/analytics/research/chart-datasets/' + id)
    return english ? table('chart-datasets', 'analytics/charts/index') : ['ChartDataset', 'analytics/chart-datasets/' + id + '/pages/001']
  if (path === '/analytics/research/' + id) return ['ResearchCatalog', 'research/index']
}

export function entryLinks(path: string, args: Query, english: boolean, release: string,
  views: Record<string, string[]>) {
  if (!/^web-release-[a-zA-Z0-9_-]+$/.test(release)) return ''
  const target = entry(path, args, english)
  if (!target) return ''
  const [view, ...docs] = target
  const assets = views[english ? 'English' : view] ?? []
  const base = '/api/v1/web-releases/' + release + '/'
  return assets.filter(file => /^assets\/[\w.-]+\.(js|css)$/.test(file)).map(file =>
    file.endsWith('.css') ? '<link rel="preload" as="style" crossorigin href="/' + file + '">'
      : '<link rel="modulepreload" crossorigin href="/' + file + '">').join('') +
    docs.map(doc => '<link rel="preload" as="fetch" crossorigin href="' + base +
      (doc.startsWith('@') ? doc.slice(1) : 'documents/' + doc + '.json') + '">').join('')
}
