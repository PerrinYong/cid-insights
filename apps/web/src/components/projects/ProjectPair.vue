<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, shallowRef, watch } from 'vue'
import { english as en } from '@/locale'
import { label } from '@/english/catalog'
import { introduction } from '@/english/introductions'
import { labelDimensionValue } from '@/taxonomy/labels'
import type { ServingProject } from '@/types/serving'

const props = defineProps<{ rows?: ServingProject[] }>()
const emit = defineEmits<{ cancel: [] }>()
const selected = defineModel<ServingProject[]>({ default: () => [] })
const bar = ref<HTMLElement>()
const dialog = ref<HTMLDialogElement>()
const start = ref<HTMLButtonElement>()
const t = (zh: string, english: string) => en ? english : zh
const unknown = t('未说明', 'Not documented')
const unreviewed = t('暂无已审核分析', 'No reviewed analysis')
const picked = (row: ServingProject) => selected.value.some(p => p.project_id === row.project_id)
const full = computed(() => selected.value.length === 2)

// English cards come from the shared HTML renderer. Mount Vue controls beside the
// actual links only while selecting, never in the server preview or inside anchors.
const targets = shallowRef<{ row: ServingProject; el: Element }[]>([])
watch([bar, () => props.rows], ([root, rows]) => {
  const container = root?.parentElement
  targets.value = []
  if (!container || !rows?.length) return
  const byId = new Map(rows.map(row => [row.project_id, row]))
  const links = container.querySelectorAll<HTMLAnchorElement>(en ? '.en-body article h3 a' : 'tbody td:first-child > a')
  targets.value = Array.from(links).flatMap(link => {
    const row = byId.get(link.pathname.split('/').pop()!)
    return row && link.parentElement ? [{ row, el: link.parentElement }] : []
  })
}, { flush: 'post' })

const top = ref(0)
let observer: ResizeObserver | undefined
onMounted(() => {
  const nav = document.querySelector('.top-nav')
  if (!nav) return
  const measure = () => { top.value = nav.getBoundingClientRect().height }
  measure()
  observer = new ResizeObserver(measure)
  observer.observe(nav)
})
onUnmounted(() => observer?.disconnect())

function toggle(row: ServingProject) {
  if (picked(row)) selected.value = selected.value.filter(p => p.project_id !== row.project_id)
  else if (!full.value) selected.value = [...selected.value, row]
}
function cancel() {
  const entry = bar.value?.parentElement?.querySelector<HTMLButtonElement>('.pair-toggle')
  // Removing checkboxes changes wrapping and row heights. Keep the same project
  // in view, even if the list above it becomes much shorter.
  const bottom = bar.value?.getBoundingClientRect().bottom ?? 0
  const visible = targets.value.flatMap(({ row, el }) => {
    const link = el.querySelector('a')
    const y = link?.getBoundingClientRect().top
    return link && y !== undefined && y >= bottom && y < innerHeight ? [{ link, y, row }] : []
  })
  const anchor = visible.find(item => item.row.project_id === selected.value.at(-1)?.project_id) ?? visible[0]
  const nearEntry = (entry?.getBoundingClientRect().top ?? -1) >= top.value
  emit('cancel')
  void nextTick(() => {
    if (anchor && !nearEntry) window.scrollBy(0, anchor.link.getBoundingClientRect().top - anchor.y)
    const focus = nearEntry ? entry : anchor?.link ?? entry
    focus?.focus({ preventScroll: true })
  })
}
function show() {
  if (!full.value || !dialog.value) return
  dialog.value.showModal()
  dialog.value.scrollTop = 0
}
const fields = [
  ['summary', t('简介', 'Summary')],
  ['primary_domain', t('领域', 'Category')],
  ['primary_jtbd', t('主要任务', 'Main task')],
  ['product_form', t('产品形态', 'Product form')],
  ['delivery_mode', t('运行方式', 'Delivery')],
  ['pricing_model', t('收费记录', 'Pricing notes')],
] as const
function terms(key: string, values: (string | null | undefined)[]) {
  return values.filter((v): v is string => !!v && v !== 'unknown').map(v =>
    en ? key === 'pricing_model' && !/^[a-z_]+$/.test(v) ? v : label(v) : labelDimensionValue(key, v),
  ).join(' · ')
}
function describe(p: ServingProject) {
  const reviewed = p.analysis_status === 'approved'
  const translated = en && reviewed && introduction(p.project_id, p.one_sentence)
  const values = [
    translated || p.one_sentence,
    terms('primary_domain', [p.primary_domain]),
    terms('primary_jtbd', [p.primary_jtbd]),
    terms('product_form', p.product_forms),
    terms('delivery_mode', p.delivery_modes),
    terms('pricing_model', p.pricing_models ?? []),
  ]
  return { project: p, cells: values.map((value, i) => {
    const text = !reviewed && (i || !value) ? unreviewed : value || unknown
    return { text, original: en && /[\u3400-\u9fff]/.test(text) }
  }) }
}
const columns = computed(() => selected.value.map(describe))
function name(p: ServingProject, peers = selected.value) {
  if (!peers.some(other => other.project_id !== p.project_id && other.project_name === p.project_name)) return p.project_name
  const form = terms('product_form', p.product_forms)
  return p.project_name + ' · ' + (form || p.developer_name)
}
</script>

<template>
  <div ref="bar" class="pair-bar" :style="{ top: top + 'px' }">
    <span role="status">{{ t('已选', 'Selected') }} {{ selected.length }}/2</span>
    <div v-if="selected.length" class="picks">
      <button v-for="p in selected" :key="p.project_id" :title="name(p)"
        :aria-label="t('移除 ', 'Remove ') + name(p)" @click="toggle(p)">
        <span>{{ name(p) }}</span> ×
      </button>
    </div>
    <span v-else class="prompt">{{ t('勾选两个项目', 'Select two projects') }}</span>
    <button ref="start" class="start" :disabled="!full" aria-haspopup="dialog" @click="show">{{ t('查看对比', 'View comparison') }}</button>
    <button @click="cancel">{{ t('取消', 'Cancel') }}</button>
  </div>
  <Teleport v-for="{ row, el } in targets" :key="row.project_id" :to="el">
    <label class="pair-check">
      <input type="checkbox" :checked="picked(row)" :disabled="full && !picked(row)"
        :aria-label="t('选择 ', 'Select ') + name(row, props.rows)" @change="toggle(row)" />
    </label>
  </Teleport>
  <Teleport to="body">
    <dialog ref="dialog" aria-labelledby="pair-title" class="pair-dialog" @close="start?.focus({ preventScroll: true })">
      <header>
        <h2 id="pair-title">{{ t('项目对比', 'Project comparison') }}</h2>
        <button autofocus @click="dialog?.close()">{{ t('关闭', 'Close') }} ×</button>
      </header>
      <div class="pair-names">
        <RouterLink v-for="{ project } in columns" :key="project.project_id" :to="'/projects/' + project.project_id"
          target="_blank" rel="noopener" :title="t('在新标签页查看项目详情', 'Open project details in a new tab')">
          {{ name(project) }} <span aria-hidden="true">↗</span>
          <span class="sr-only">{{ t('在新标签页查看项目详情', 'Open project details in a new tab') }}</span>
        </RouterLink>
      </div>
      <section v-for="([key, title], index) in fields" :key="key">
        <h3>{{ title }}</h3>
        <div class="pair-values">
          <div v-for="{ project, cells } in columns" :key="project.project_id">
            <strong>{{ name(project) }}</strong>
            <small v-if="cells[index].original">Chinese original</small>
            <span :lang="cells[index].original ? 'zh-CN' : undefined">{{ cells[index].text }}</span>
          </div>
        </div>
      </section>
    </dialog>
  </Teleport>
</template>

<style scoped>
.pair-bar { display:flex; align-items:center; gap:12px; padding:7px 14px; position:sticky; z-index:5; background:var(--surface); border-block:1px solid var(--line); font-size:14px; }
.pair-bar span, .pair-bar button { white-space:nowrap; }
.pair-bar .picks, .pair-bar .prompt { display:flex; gap:8px; flex:1; min-width:0; }
.pair-bar button, .pair-dialog button { display:flex; align-items:center; justify-content:center; gap:6px; border-radius:6px; height:36px; padding:0 10px; color:var(--blue); background:transparent; cursor:pointer; font-weight:600; }
.pair-bar .picks button { min-width:0; background:var(--blue-soft); }
.picks span { overflow:hidden; text-overflow:ellipsis; }
.pair-bar > button { margin:0; }
.pair-bar .start { background:var(--blue); color:var(--surface); transition:none; }
.pair-bar button:disabled { color:var(--ink-faint); background:var(--surface-muted); cursor:default; }
.pair-bar .prompt { color:var(--ink-faint); }
.pair-check { position:absolute; inset:0 auto auto 0; display:grid; place-items:center; width:30px; height:32px; z-index:1; cursor:pointer; }
.pair-check input { margin:0; width:18px; height:18px; padding:0; cursor:pointer; accent-color:var(--blue); }
.pair-check input:disabled { cursor:not-allowed; }
:global(.library td:first-child:has(> .pair-check)) { position:relative; padding-left:50px; }
:global(.library td:first-child > .pair-check) { left:12px; top:15px; }
:global(.en-body h3:has(> .pair-check)) { position:relative; padding-left:34px; }
:global(.en-body h3:has(> .pair-check) a::after) { content:none; }
:global(.pair-bar ~ .en-body :is(a, input, select, summary, button)) { scroll-margin-top:180px; }
:global(.library.comparing :is(a, input, select, summary, button)) { scroll-margin-top:180px; }
.pair-dialog { border:1px solid var(--line); border-radius:12px; width:min(840px,94vw); max-height:85dvh; padding:0 24px 20px; color:var(--ink); background:var(--surface); overflow-wrap:anywhere; overscroll-behavior:contain; }
.pair-dialog::backdrop { background:rgb(10 20 40 / .48); }
:global(html:has(dialog.pair-dialog[open])) { overflow:hidden; }
.pair-dialog header { display:flex; align-items:center; justify-content:space-between; padding:14px 0; position:sticky; top:0; background:var(--surface); }
.pair-dialog h2 { font-size:20px; margin:0; }
.pair-dialog h3 { margin-bottom:6px; font-size:14px; color:var(--ink-faint); }
.pair-dialog section { padding:12px 0; border-top:1px solid var(--line); }
.pair-names,.pair-values { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:24px; font-size:15px; }
.pair-names { padding:0 0 14px; font-size:18px; font-weight:650; color:var(--blue); background:var(--surface); }
@media(min-width:681px) {
  .pair-names { position:sticky; top:64px; border-bottom:1px solid var(--line); }
  .pair-names + section { border:0; }
}
.pair-names a:hover { text-decoration:underline; }
.pair-values strong { display:none; }
.pair-values small { display:block; color:var(--ink-faint); }
@media(max-width:980px) {
  :global(.library td:first-child:has(> .pair-check)) { padding-left:34px; }
  :global(.library td:first-child > .pair-check) { left:-4px; top:0; }
}
@media(max-width:680px) {
  .pair-bar { flex-wrap:wrap; gap:4px; padding:6px; font-size:13px; }
  .pair-bar .picks { order:1; flex-basis:100%; }
  .pair-bar .picks button { max-width:calc(50% - 4px); height:32px; }
  .pair-bar .prompt { display:none; }
  .pair-bar .start { margin-left:auto; }
  .pair-bar button { padding:0 6px; }
  .pair-dialog { padding:0 16px 12px; }
  .pair-dialog h2 { font-size:17px; }
  .pair-names,.pair-values { grid-template-columns:minmax(0,1fr); gap:10px; }
  .pair-names { font-size:16px; gap:4px; }
  .pair-values strong { display:block; font-size:14px; }
}
</style>
