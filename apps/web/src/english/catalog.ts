import type { Page } from '@/seo/pages'

export function page(heading: string, description: string, title = heading, exclude = false): Page {
  return { heading, description, title, exclude }
}

export const catalogEn: Record<string, Page> = {
  '/': page('What are Chinese indie developers building?',
    'Explore independent products from China. See who uses them, how they work and what has changed across the public directory.',
    'Chinese independent developer projects and trends'),
  '/projects': page('Indie products from China',
    'Search by product, maker or technology. Narrow the directory by audience, problem and delivery model. Names appear as listed by their creators.',
    'Browse indie products by Chinese developers'),
  '/analytics': page('Data & trends',
    'Start with a question about the projects in the directory. Follow the numbers back to a time window, a sample and individual products.',
    'Chinese indie product data and trends'),
  '/analytics/overview': page('How the projects break down',
    'Compare product categories, AI roles, listing status and sources. Each chart shows its own sample size.',
    'Chinese indie project statistics by category and AI use'),
  '/analytics/monthly': page('Chinese indie projects added by month',
    'New entries by complete calendar month. Dates refer to the first directory listing. A product may have launched earlier.',
    'Monthly indie project listings in China'),
  '/analytics/trends': page('What changed in new listings?',
    'Compare each feature’s share of recent listings with its earlier baseline. Open a comparison for dates, coverage and examples. Changes are in percentage points.',
    'Software trend analysis of Chinese indie projects'),
  '/analytics/relationships': page('Which features appear together?',
    'Compare audiences, tasks, product formats and pricing across analyzed projects. A recurring combination alone cannot establish cause.',
    'Indie products by target audience, task and format'),
  '/analytics/relationships/associations': page('Feature combinations',
    'These totals describe recurring combinations of attributes in the sample. A project can contribute to several combinations.', undefined, true),
  '/analytics/research/charts': page('Research charts',
    'Explore snapshots, weekly and monthly series, and cross-tabulations. Open a chart to inspect counts, shares and the underlying sample.',
    'Chinese indie project charts and tech stack data'),
  '/reports': page('Research reports',
    'Read monthly observations, longer comparisons and in-depth studies of Chinese independent software. Follow the evidence back to individual projects.',
    'Chinese indie developer reports and product research'),
}

export const notFoundEn = page('Page not found', 'This address is missing from the current public edition. Try the project directory or reports.', undefined, true)
export const unavailableEn = page('Data temporarily unavailable', 'Please try loading this page again in a moment.', undefined, true)

const labels: Record<string, string> = {
  ai_rewrite: 'AI rewriting', voice_qa: 'Voice Q&A', official_readme: 'Official README',
  primary_domain: 'Product category', primary_jtbd: 'Main task', ai_role: 'Role of AI', ai_model: 'AI model',
  target_user: 'Audience', user: 'Audience', human_need: 'User need', source_board: 'Directory section',
  status: 'Listing status', capability: 'Feature', delivery_mode: 'Delivery', product_form: 'Product format',
  technical_domain: 'Technology area', technology: 'Technology', technical_layer: 'Technology layer',
  monetization_status: 'Commercial status', pricing_model: 'Pricing', open_source: 'Open source',
  ai_tools: 'AI tools', cli: 'Command line', api: 'API', service_and_api: 'Services and APIs',
  general_users: 'General users', web: 'Web app', local_first: 'Local-first', self_hosted: 'Self-hosted',
  active: 'Active', developing: 'In development', closed: 'Closed', unknown: 'Unknown', none: 'None',
  javascript: 'JavaScript', typescript: 'TypeScript', nodejs: 'Node.js', nextjs: 'Next.js', sqlite: 'SQLite',
  mysql: 'MySQL', postgresql: 'PostgreSQL', react_native: 'React Native', fastapi: 'FastAPI', ffmpeg: 'FFmpeg',
  ocr: 'OCR', webassembly: 'WebAssembly', hardware_and_iot: 'Hardware and IoT', marketing_growth: 'Marketing and growth',
  social_entertainment: 'Social and entertainment', iso_week: 'Weekly', calendar_month: 'Monthly',
  snapshot: 'Snapshot', matrix: 'Cross-tabulation', 'source-activity': 'Directory activity',
  'validated-signals': 'Trend comparisons', watch: 'Watchlist', insufficient: 'Insufficient evidence',
  moderate: 'Moderate evidence', strong: 'Strong evidence', approved: 'Analyzed', stale: 'Needs an update',
  not_analyzed: 'Awaiting analysis', topic: 'In depth', trend: 'Trend report', monthly: 'Monthly report',
  'metric-definitions': 'Metric definitions', 'period-populations': 'Period samples', 'rolling-windows': 'Rolling windows',
}
export function label(value?: string | null): string {
  if (!value) return 'Unknown'
  if (Object.prototype.hasOwnProperty.call(labels, value)) return labels[value]
  return value.charAt(0).toUpperCase() + value.slice(1).replace(/[_-]+/g, ' ')
}
export function terms(values: string[] = []) {
  return values.map(label).join(', ') || 'Unknown'
}
export function chartName(id: string) {
  const key = id.replace(/^chart-dataset-/, '')
  const match = key.match(/^(iso_week|calendar_month|matrix|snapshot)-(.+)$/)
  return match ? label(match[1]) + ' · ' + match[2].split('__').map(label).join(' × ') : label(key)
}
