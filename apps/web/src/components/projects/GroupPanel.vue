<script setup lang="ts">
import { computed, ref, watch, shallowRef } from 'vue'
import { useRoute, useRouter, type LocationQueryRaw } from 'vue-router'
import { english as en } from '@/locale'
import { axes, groupKeys, type Axis, type Groups } from '@/projects/groups'
import { label } from '@/english/catalog'
import { labelDimension, labelDimensionValue } from '@/taxonomy/labels'

const props = defineProps<{ facets: Record<string, string[]>; groups?: Groups }>()
const route = useRoute()
const router = useRouter()
const t = (zh: string, english: string) => en ? english : zh
const dimension = (k: Axis) => en ? label(axes[k][0]) : labelDimension(axes[k][0])
const value = (k: Axis, v: string) => en ? label(v) : labelDimensionValue(axes[k][0], v)
const options = (k: Axis) => (props.facets[k === 'user' ? k : axes[k][0]] ?? []).filter(v => v !== 'unknown')
function initial(side: string, key: Axis, fallback: string) {
  const [axis, v] = String(route.query[side] || '').split(':')
  if (Object.hasOwn(axes, axis) && options(axis as Axis).includes(v)) return { axis: axis as Axis, value: v }
  const current = String(route.query[key] || fallback)
  return { axis: key, value: options(key).includes(current) ? current : options(key)[0] }
}
const pair = ref([initial('left', 'domain', 'media_processing'), initial('right', 'jtbd', 'process_media')])
watch(() => [route.query.left, route.query.right], () => {
  pair.value = [initial('left', 'domain', 'media_processing'), initial('right', 'jtbd', 'process_media')]
})
const preset = ref('convert_files')
watch(() => route.query.jtbd, task => { preset.value = task === 'automate_workflow' ? task : 'convert_files' }, { immediate: true })
const windowLabel = shallowRef('')
watch(() => route.query.window, async (key, _, cleanup) => {
  windowLabel.value = ''
  if (typeof key !== 'string') return
  let stale = false
  cleanup(() => { stale = true })
  const [side, id] = key.split(':')
  if (side !== 'baseline' && side !== 'recent') return
  try {
    const { comparisons, metric } = await import('@/projects/periods')
    const row = (await comparisons()).find(r => r.comparison_id === id)
    if (stale || !row) return
    const { dimension, category } = metric(row)
    const periods = row[`${side}_period_ids`]
    windowLabel.value = periods[0] + ' – ' + periods.at(-1) + t(' · 来源指标 ', ' · Original measure ') + (en ? label(dimension) + ' · ' + label(category) :
      labelDimension(dimension) + ' · ' + labelDimensionValue(dimension, category))
  } catch { if (!stale) windowLabel.value = t('时间信息暂不可用', 'Window unavailable') }
}, { immediate: true })
const terms = computed(() => pair.value.map(item => item.axis + ':' + item.value))
const active = computed(() => terms.value[0] === route.query.left && terms.value[1] === route.query.right)
const valid = computed(() => pair.value[0].axis !== pair.value[1].axis ||
  [...terms.value].sort().join() === 'form:desktop,form:web')
const labels = computed(() => pair.value.map(p => dimension(p.axis) + ' · ' + value(p.axis, p.value)))
const titles = computed(() => ({
  both: t('两项都符合', 'Both'), left: t('仅', 'Only ') + labels.value[0],
  right: t('仅', 'Only ') + labels.value[1], neither: t('两项均未标明', 'Neither tag'),
}))
function location(group?: string) {
  const query: LocationQueryRaw = { ...route.query, left: terms.value[0], right: terms.value[1], group, page: undefined }
  for (const p of pair.value) delete query[p.axis]
  return { path: '/projects', query }
}
function runPreset() {
  void router.push({ path: '/projects', query: { analysis: 'approved', delivery: 'local_first',
    jtbd: preset.value, left: 'form:web', right: 'form:desktop' } })
}
const total = computed(() => Object.values(props.groups ?? {}).reduce((n, count) => n + count, 0))
const clear = computed(() => ({ path: '/projects', query: { ...route.query, left: undefined, right: undefined, group: undefined, page: undefined } }))
</script>

<template>
  <div class="compare-filters">
    <div v-if="route.query.window">
      {{ t('首次收录', 'First listed') }} · {{ windowLabel }}
      <RouterLink :to="{ query: { ...route.query, window: undefined, page: undefined } }">{{ t('移除时间限制', 'Remove time filter') }}</RouterLink>
    </div>
    <details :open="!!route.query.left">
      <summary>{{ t('对比两个筛选条件', 'Compare two filters') }}</summary>
      <p>{{ t('以当前搜索和其余筛选为范围，替换以下两个维度的原条件。未标明不代表不支持。', 'Use the current search and other filters, replacing the two dimensions below. Missing tags do not rule out support.') }}</p>
      <div class="axes">
        <div v-for="(p, i) in pair" :key="i">
          <select v-model="p.axis" :aria-label="t('维度', 'Dimension ') + (i + 1)" @change="p.value = options(p.axis)[0]">
            <option v-for="(_, k) in axes" :key="k" :value="k">{{ dimension(k) }}</option>
          </select>
          <select v-model="p.value" :aria-label="t('条件', 'Value ') + (i + 1)">
            <option v-for="v in options(p.axis)" :key="v" :value="v">{{ value(p.axis, v) }}</option>
          </select>
        </div>
      </div>
      <p v-if="!valid">{{ t('请选择不同维度，或使用网页与桌面预设。', 'Choose distinct dimensions or the web/desktop preset.') }}</p>
      <button :disabled="!valid" @click="router.push(location())">{{ t('查看分组', 'Show groups') }}</button>
      <RouterLink v-if="route.query.left" :to="clear">{{ t('清除分组', 'Clear groups') }}</RouterLink>
      <div v-if="active && groups" class="buckets">
        <RouterLink custom :to="location()" v-slot="{ href, navigate }"><a :href="href" :aria-current="!route.query.group ? 'true' : undefined" @click="navigate">{{ t('全部', 'All') }} · {{ total }}</a></RouterLink>
        <RouterLink v-for="key in groupKeys" :key="key" custom :to="location(key)" v-slot="{ href, navigate }"><a :href="href" :aria-current="route.query.group === key ? 'true' : undefined" @click="navigate">{{ titles[key] }} · {{ groups[key] }}</a></RouterLink>
      </div>
      <div class="preset">
        <label>{{ t('按任务看交付形态', 'Compare delivery by task') }}
          <select v-model="preset">
            <option v-for="v in ['convert_files', 'automate_workflow']" :key="v" :value="v">{{ value('jtbd', v) }}</option>
          </select>
        </label>
        <button @click="runPreset">{{ t('网页与桌面对比', 'Web vs desktop') }}</button>
        <p>{{ t('预设会重置搜索，限定已分析的本地优先项目。双端项目只计一次。', 'This preset resets search to analyzed local-first projects. Products on both platforms count once.') }}</p>
      </div>
    </details>
  </div>
</template>

<style scoped>
.compare-filters { font-size: 14px; padding: 12px 16px; border-block: 1px solid var(--line); margin-bottom: 12px; }
summary, a, button { color: var(--blue); cursor: pointer; font-weight: 600; }
.compare-filters button, .compare-filters select { max-width: 100%; width: auto; background: var(--surface); border: 1px solid var(--line-strong); border-radius: 6px; padding: 7px 10px; min-height: 40px; margin: 4px 10px 4px 0; }
.compare-filters select { color: var(--ink); }
.compare-filters button { color: var(--blue); }
.axes, .buckets { display: flex; flex-wrap: wrap; gap: 8px; }
.axes > div { min-width: 0; }
.buckets a { padding: 10px 8px; }
.buckets a[aria-current] { background: var(--blue-soft); text-decoration: underline; }
.preset { border-top: 1px solid var(--line); margin-top: 12px; padding-top: 8px; }
p { color: var(--ink-soft); margin: 10px 0; }
</style>
