<script setup lang="ts">
import { computed } from 'vue'

type ScopeType = 'snapshot' | 'cumulative' | 'monthly_increment' | 'trend'
const props = withDefaults(defineProps<{
  scope: ScopeType
  asOf?: string | null
  periodStart?: string | null
  periodEnd?: string | null
  sampleCount?: number | null
  denominator?: number | null
  dataUpdatedAt?: string | null
  completePeriod?: boolean
}>(), { completePeriod: undefined })

const formatter = new Intl.DateTimeFormat('zh-CN', { year: 'numeric', month: 'long', day: 'numeric', timeZone: 'Asia/Shanghai' })
function date(value?: string | null): string {
  if (!value) return '时间未记录'
  if (/^\d{4}-\d{2}$/.test(value)) {
    const [year, month] = value.split('-')
    return `${year}年${Number(month)}月`
  }
  if (/^\d{4}-W\d{2}$/.test(value)) return value.replace(/^(\d{4})-W(\d+)$/, '$1 年第 $2 周')
  const parsed = new Date(value)
  return Number.isNaN(parsed.getTime()) ? value : formatter.format(parsed)
}
const label = computed(() => {
  if (props.scope === 'snapshot') return `数据快照：截至 ${date(props.asOf ?? props.dataUpdatedAt)}`
  if (props.scope === 'cumulative') return `累计构成：截至 ${date(props.periodEnd ?? props.asOf)}`
  if (props.scope === 'monthly_increment') return `月内新增：${date(props.periodStart)}—${date(props.periodEnd)}`
  return `跨期趋势：${date(props.periodStart)}—${date(props.periodEnd)}`
})
</script>

<template>
  <aside class="time-scope" aria-label="时间和样本范围">
    <strong>{{ label }}</strong>
    <span v-if="sampleCount != null">{{ sampleCount.toLocaleString('zh-CN') }} 个项目样本</span>
    <span v-if="denominator != null">分母 {{ denominator.toLocaleString('zh-CN') }}</span>
    <span v-if="completePeriod === false" class="time-scope__warning">当前周期尚未结束</span>
    <span v-if="dataUpdatedAt">数据更新 {{ date(dataUpdatedAt) }}</span>
  </aside>
</template>

<style scoped>
.time-scope { display: flex; gap: 8px 14px; align-items: center; flex-wrap: wrap; padding: 12px 15px; border: 1px solid var(--line); border-radius: var(--radius-sm); color: var(--ink-soft); background: var(--surface); font-size: 12px; }
.time-scope strong { color: var(--ink); }
.time-scope__warning { color: var(--gold-strong); font-weight: 700; }
</style>
