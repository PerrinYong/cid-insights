import type { ProjectFilters } from './project-explorer'
import type { ServingProject, ProjectPagePayload } from '@/types/serving'
import type { Query } from '@/seo/pages'

export const axes = {
  domain: ['primary_domain', 'domain', 'primary_domain'],
  jtbd: ['primary_jtbd', 'jtbd', 'primary_jtbd'],
  user: ['target_user', 'user', 'user_tags'],
  form: ['product_form', 'productForm', 'product_forms'],
  delivery: ['delivery_mode', 'deliveryMode', 'delivery_modes'],
} as const
export type Axis = keyof typeof axes
export const groupKeys = ['both', 'left', 'right', 'neither'] as const
export function conflictingAxes(query: Query) {
  return [query.left, query.right].some(term => {
    if (typeof term !== 'string') return false
    const axis = term.split(':')[0]
    return Object.hasOwn(axes, axis) && !!query[axis]
  })
}
export type Groups = NonNullable<ProjectPagePayload['groups']>
export function scopeParams(query: Query) {
  const single = (k: string) => typeof query[k] === 'string' ? query[k] : undefined
  return { left: single('left'), right: single('right'), group: single('group'), window: single('window') }
}

export function baseFilters(filters: ProjectFilters) {
  const result = { ...filters }
  for (const term of [filters.left, filters.right]) {
    if (!term) continue
    const key = term.split(':')[0] as Axis
    if (!Object.hasOwn(axes, key)) throw new Error('Invalid axis')
    result[axes[key][1]] = ''
  }
  return result
}

export function grouped(rows: ServingProject[], filters: Pick<ProjectFilters, 'left' | 'right' | 'group'>) {
  if (!filters.left && !filters.right && !filters.group) return { rows, groups: undefined }
  const [left, right] = [filters.left, filters.right].map(term => {
    const [key, value] = (term ?? '').split(':')
    if (!Object.hasOwn(axes, key) || !value || value === 'unknown') throw new Error('Invalid comparison')
    const field = axes[key as Axis][2]
    return (r: ServingProject) => Array.isArray(r[field]) ? r[field].includes(value) : r[field] === value
  })
  const groups: Groups = { both: 0, left: 0, right: 0, neither: 0 }
  const result = rows.filter(row => {
    const key = left(row) ? right(row) ? 'both' : 'left' : right(row) ? 'right' : 'neither'
    groups[key]++
    return !filters.group || key === filters.group
  })
  return { rows: result, groups }
}
