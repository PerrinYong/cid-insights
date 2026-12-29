import values from './values.json'
import { aboutEn } from '@/content/about'
import type { Page } from '@/seo/pages'

export function page(heading: string, description: string, title = heading, exclude = false): Page {
  return { heading, description, title, exclude }
}

export const catalogEn: Record<string, Page> = {
  '/projects/compare': page('Compare projects', 'Compare selected projects using published sources.', 'Compare projects', true),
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
  '/about': aboutEn.page,
}

export const notFoundEn = page('Page not found', 'This address is missing from the current public edition. Try the project directory or reports.', undefined, true)
export const unavailableEn = page('Data temporarily unavailable', 'Please try loading this page again in a moment.', undefined, true)

const labels: Record<string, string> = values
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
