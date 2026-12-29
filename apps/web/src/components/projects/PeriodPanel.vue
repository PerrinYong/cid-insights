<script setup lang="ts">
import { computed, ref, shallowRef, watch, onMounted } from 'vue'
import { english as en } from '@/locale'
import { label } from '@/english/catalog'
import { labelDimension, labelDimensionValue } from '@/taxonomy/labels'
import { loadSignalIndex } from '@/data/serving-client'
import { comparisons, metric, periodQuery, type Comparison } from '@/projects/periods'
import type { SignalSummary } from '@/types/serving'

const t = (zh: string, english: string) => en ? english : zh
const rows = shallowRef<Comparison[]>([])
const signals = shallowRef<SignalSummary[]>([])
const busy = ref(false)
const error = ref(false)
const dimension = ref('primary_domain')
const category = ref('developer_tools')
const choice = ref('')
const panel = ref<HTMLDetailsElement>()
onMounted(() => {
  if (history.state?.comparison && panel.value) panel.value.open = true
})
const dimensions = computed(() => [...new Set(rows.value.map(r => metric(r).dimension))])
const categories = computed(() => [...new Set(rows.value.filter(r => metric(r).dimension === dimension.value).map(r => metric(r).category))])
const available = computed(() => rows.value.filter(r => metric(r).dimension === dimension.value && metric(r).category === category.value)
  .sort((a, b) => a.metric_id.localeCompare(b.metric_id)))
const current = computed(() => available.value.find(r => r.comparison_id === choice.value) || available.value[0])
function toggle() {
  if (panel.value?.open) {
    if (!rows.value.length) void load()
    else history.replaceState({ ...history.state, comparison: current.value?.comparison_id }, '')
  } else history.replaceState({ ...history.state, comparison: null }, '')
}
watch(current, row => {
  if (row && panel.value?.open) history.replaceState({ ...history.state, comparison: row.comparison_id }, '')
})
const signal = computed(() => signals.value.find(s => s.metric_id === current.value?.metric_id &&
  s.baseline_share === current.value.baseline_share && s.recent_share === current.value.recent_share))
const sides = ['baseline', 'recent'] as const
const range = (ids: string[]) => ids.length === 1 ? ids[0] : ids[0] + ' – ' + ids[ids.length - 1]
function changeDimension() {
  category.value = categories.value[0]
  choice.value = ''
}
async function load() {
  if (rows.value.length || busy.value) return
  busy.value = true
  error.value = false
  try {
    const [data, index] = await Promise.all([comparisons(), loadSignalIndex()])
    rows.value = data
    signals.value = index.signals
    const saved = data.find(r => r.comparison_id === history.state?.comparison)
    if (saved) {
      dimension.value = metric(saved).dimension
      category.value = metric(saved).category
      choice.value = saved.comparison_id
    }
    if (!dimensions.value.includes(dimension.value)) dimension.value = dimensions.value[0]
    if (!categories.value.includes(category.value)) changeDimension()
  } catch { error.value = true } finally { busy.value = false }
}
</script>
<template>
  <details ref="panel" class="period-panel panel" @toggle="toggle">
    <summary>{{ t('比较两个首次收录时段', 'Compare first listing periods') }}</summary>
    <p v-if="busy" role="status">{{ t('读取正式比较…', 'Loading comparisons…') }}</p>
    <button v-else-if="error" @click="load">{{ t('加载失败，重试', 'Retry') }}</button>
    <template v-else-if="current">
      <p>{{ t('按首次进入名录的时间统计，仅比较完整周期。收录日期不等于发布日期。', 'Based on first listings in complete periods. Listing dates can differ from launch dates.') }}</p>
      <div class="controls">
        <label>{{ t('维度', 'Dimension') }}<select v-model="dimension" @change="changeDimension">
          <option v-for="d in dimensions" :key="d" :value="d">{{ en ? label(d) : labelDimension(d) }}</option>
        </select></label>
        <label>{{ t('指标', 'Measure') }}<select v-model="category" @change="choice = ''">
          <option v-for="c in categories" :key="c" :value="c">{{ en ? label(c) : labelDimensionValue(dimension, c) }}</option>
        </select></label>
        <label>{{ t('比较窗口', 'Window') }}<select :value="current.comparison_id" @change="choice = ($event.target as HTMLSelectElement).value">
          <option v-for="r in available" :key="r.comparison_id" :value="r.comparison_id">
            {{ metric(r).grain === 'iso_week' ? t('周', 'Weekly') : t('月', 'Monthly') }} · {{ range(r.baseline_period_ids) }} / {{ range(r.recent_period_ids) }}
          </option>
        </select></label>
      </div>
      <div class="periods">
        <section v-for="side in sides" :key="side">
          <strong>{{ range(current[`${side}_period_ids`]) }}</strong>
          <p>{{ current[`${side}_count`] }} / {{ current[`${side}_denominator`] }} {{ t('个已分析项目', 'analyzed projects') }}
            · {{ Number.isFinite(current[`${side}_share`]) ? (current[`${side}_share`] * 100).toFixed(1) + '%' : '—' }}</p>
          <RouterLink v-if="periodQuery(current, side)" :to="{ path: '/projects', query: periodQuery(current, side) }">{{ t('查看这期项目', 'View these projects') }} →</RouterLink>
        </section>
      </div>
      <p>{{ current.comparable ? t('可比较', 'Comparable') : t('覆盖或精度不足，仅看描述数据', 'Insufficient coverage or precision. Descriptive only.') }}
        · {{ Number.isFinite(current.share_change_pp) ? current.share_change_pp.toFixed(2) + t(' 个百分点', ' percentage points') : '—' }}</p>
      <RouterLink v-if="signal" :to="'/analytics/trends/' + signal.insight_id">{{ t('查看证据与代表项目', 'See evidence and examples') }} →</RouterLink>
    </template>
    <p v-else>{{ t('暂无完整周期', 'No complete periods') }}</p>
  </details>
</template>
<style scoped>
.period-panel { padding: 16px; margin: 14px 0; font-size: 15px; overflow-wrap: anywhere; }
summary, a, button { color: var(--blue); cursor: pointer; font-weight: 650; }
.controls, .periods { display: flex; gap: 14px; flex-wrap: wrap; }
label { min-width: 0; }
.period-panel select { display: block; max-width: 100%; background: var(--surface); color: var(--ink); border: 1px solid var(--line-strong); padding: 8px; min-height: 42px; border-radius: 6px; }
.periods section { flex: 1 1 255px; margin: 14px 0 0; background: var(--surface-muted); padding: 14px; }
p { margin: 10px 0; line-height: 1.6; }
</style>
