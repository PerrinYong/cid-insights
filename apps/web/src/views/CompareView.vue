<script setup lang="ts">
import { computed, shallowRef, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { loadCurrentVersion, loadProject } from '@/data/serving-client'
import { english as en } from '@/locale'
import { catalogEn, label } from '@/english/catalog'
import { reviewedProfile } from '@/english/profiles'
import { labelDimensionValue } from '@/taxonomy/labels'
import { choices, comparisonIds, compareTo, lastDirectory } from '@/projects/compare'
import { applyHead } from '@/seo/head'
import { catalog } from '@/seo/pages'
import type { ProjectDetailPayload } from '@/types/serving'

const route = useRoute()
const router = useRouter()
const t = (zh: string, english: string) => en ? english : zh
const unknown = t('资料未说明', 'Not documented')
const ids = computed(() => comparisonIds(route.query.ids))
const questions = [
  t('服务谁', 'Audience'), t('首要任务', 'Main task'), t('怎么使用', 'Workflow'),
  t('产品形态', 'Product form'), t('运行方式', 'Delivery'), t('有记录的技术', 'Documented technology'),
  t('商业化状态', 'Monetization'), t('收费说明', 'Pricing notes'), t('限制与未知', 'Limits and unknowns'),
  t('公开依据', 'Sources'),
]
type Project = ProjectDetailPayload['project']
function describe(p: Project) {
  const a = p.analysis_status === 'approved' ? p.latest_analysis : undefined
  if (!a) return
  const profile = en && reviewedProfile(p)
  const terms = (dimension: string, values: string[] = []) => values.filter(v => v && v !== 'unknown')
    .map(v => en ? label(v) : labelDimensionValue(dimension, v)).join(' · ')
  const b = a.business_and_technology
  const m = a.product_model
  const lines = [
    terms('target_user', a.taxonomy.user_tags), terms('primary_jtbd', [a.taxonomy.primary_jtbd]),
    profile && profile.workflow || m.workflow.join(' → ') || a.editorial.one_sentence,
    terms('product_form', m.product_forms), terms('delivery_mode', m.delivery_mode),
    b.technology_facts.map(fact => fact.name).join(' · '),
    terms('monetization_status', [b.commercial_model?.monetization_status ?? '']),
    terms('pricing_model', b.pricing_model),
    profile && profile.limit || a.differentiation.limitations.join(' · '),
  ]
  const sources = p.evidence?.project_id === p.project_id ? p.evidence.evidence : []
  const links = [...new Set(sources.map(e => e.source_url))].flatMap(url => {
    if (url === p.primary_url && p.primary_link_health?.status === 'unsafe') return []
    try {
      const parsed = new URL(url)
      return /^https?:$/.test(parsed.protocol) ? [{ url, host: parsed.host + parsed.pathname + parsed.search + parsed.hash }] : []
    } catch { return [] }
  })
  return { lines, links }
}
type Column = { id: string; name: string; data?: ReturnType<typeof describe>; failed?: boolean }
const columns = shallowRef<Column[]>([])
const busy = shallowRef(false)
watch(ids, async (keys, _, cleanup) => {
  applyHead(route, (en ? catalogEn : catalog)['/projects/compare'])
  let stale = false
  cleanup(() => { stale = true })
  busy.value = keys.length >= 2
  columns.value = []
  if (!busy.value) return
  const results = await Promise.all(keys.map(async (id, i): Promise<Column> => {
    try {
      const version = await loadCurrentVersion()
      const detail = await loadProject(id)
      const p = detail.project
      if (p.project_id !== id || detail.meta.data_version !== version.data_version) throw new Error('Mixed comparison')
      return { id, name: p.project_name, data: describe(p) }
    } catch {
      return { id, name: t('项目 ', 'Project ') + (i + 1), failed: true }
    }
  }))
  if (stale) return
  columns.value = results
  choices.value = results.filter(c => !c.failed).map(({ id, name }) => ({ id, name }))
  busy.value = false
}, { immediate: true })
function remove(id?: string) {
  choices.value = choices.value.filter(p => id && p.id !== id)
  void router.replace(choices.value.length >= 2 ? compareTo(choices.value) : lastDirectory())
}
</script>

<template>
  <div class="page compare">
    <RouterLink :to="lastDirectory()">← {{ t('项目库', 'Project directory') }}</RouterLink>
    <header>
      <h1 class="page-title">{{ t('项目对比', 'Compare projects') }}</h1>
      <p>{{ t('按公开资料对照。收费记录不能证明盈利，也不能说明一次付款就能永久使用。', 'Based on public information. A listed price proves neither revenue nor a lifetime license.') }}</p>
    </header>
    <p v-if="busy" role="status">{{ t('正在读取项目…', 'Loading projects…') }}</p>
    <p v-else-if="!columns.length" class="empty">{{ t('请从项目库选择两个或三个不同的项目。', 'Select two or three different projects in the directory.') }}</p>
    <template v-else>
      <div class="line controls">
        <button @click="remove()">{{ t('清空', 'Clear') }}</button>
        <div v-for="p in columns" :key="p.id">
          <RouterLink v-if="!p.failed" :to="'/projects/' + p.id">{{ p.name }}</RouterLink>
          <strong v-else>{{ p.name }}</strong>
          <button :aria-label="t('移除 ', 'Remove ') + p.name" @click="remove(p.id)">×</button>
          <p v-if="p.failed" role="alert">{{ t('项目暂不可用，请重新加载。', 'Project unavailable. Reload to retry.') }}</p>
          <p v-else-if="!p.data">{{ t('暂无已审核分析', 'No approved analysis') }}</p>
        </div>
      </div>
      <section v-for="(q, i) in questions" :key="q" class="line">
        <h2>{{ q }}</h2>
        <div v-for="p in columns" :key="p.id">
          <RouterLink v-if="!p.failed" :to="'/projects/' + p.id">{{ p.name }}</RouterLink>
          <strong v-else>{{ p.name }}</strong>
          <template v-if="i === questions.length - 1 && p.data?.links.length">
            <a v-for="s in p.data.links" :key="s.url" :href="s.url" rel="noreferrer" target="_blank">{{ s.host }} ↗</a>
          </template>
          <p v-else-if="en && /[\u3400-\u9fff]/.test(p.data?.lines[i] || '')"><small>Chinese original</small><span lang="zh-CN">{{ p.data?.lines[i] }}</span></p>
          <p v-else>{{ p.failed ? '—' : p.data?.lines[i] || unknown }}</p>
        </div>
      </section>
    </template>
  </div>
</template>

<style scoped>
.compare { padding-top: 24px; overflow-wrap: anywhere; gap: 0; }
header { margin: 24px 0; }
.line { display: grid; grid-template-columns: 155px repeat(v-bind('columns.length'), minmax(0, 1fr)); border-top: 1px solid var(--line); align-items: start; }
.line > * { padding: 16px; }
h2 { font-size: 16px; margin: 0; }
p { color: var(--ink-soft); line-height: 1.65; margin: 6px 0; }
a, button { color: var(--blue); cursor: pointer; background: transparent; font-weight: 600; }
button { padding: 6px 12px; font-size: 15px; }
small, .line a { display: block; font-size: 13px; margin-bottom: 5px; }
.controls { background: var(--surface-muted); align-items: center; }
.controls a { display: inline; font-size: 15px; }
@media(min-width: 761px) { section:first-of-type div > :first-child { display: none; } }
@media(max-width: 760px) { .line { display: block; } .line > * { padding: 8px 12px; } h2 { background: var(--surface-muted); } }
</style>
