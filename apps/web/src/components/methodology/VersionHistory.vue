<script setup lang="ts">
import { computed, ref } from 'vue'

import type {
  ServingVersionSnapshot,
  VersionHistoryPayload,
} from '@/data/serving'

const props = defineProps<{
  history: VersionHistoryPayload
}>()

type ComparableMetric =
  | 'project_count'
  | 'analyzed_project_count'
  | 'analysis_coverage'
  | 'claim_count'
  | 'evidence_count'
  | 'evidence_snapshot_coverage'
  | 'human_review_rate'
  | 'link_check_coverage'

const comparisonMetrics: Array<{
  key: ComparableMetric
  label: string
  unit: 'count' | 'ratio'
}> = [
  { key: 'project_count', label: '去重项目', unit: 'count' },
  { key: 'analyzed_project_count', label: '正式分析', unit: 'count' },
  { key: 'analysis_coverage', label: '分析覆盖率', unit: 'ratio' },
  { key: 'claim_count', label: '证据声明', unit: 'count' },
  { key: 'evidence_count', label: '证据记录', unit: 'count' },
  {
    key: 'evidence_snapshot_coverage',
    label: '证据来源快照覆盖率',
    unit: 'ratio',
  },
  { key: 'human_review_rate', label: '人工复核率', unit: 'ratio' },
  { key: 'link_check_coverage', label: '链接检查覆盖率', unit: 'ratio' },
]

const baselineVersionId = ref(
  props.history.versions[0]?.data_version ?? props.history.current_data_version,
)
const targetVersionId = ref(props.history.current_data_version)
const baselineVersion = computed(() =>
  props.history.versions.find(
    (version) => version.data_version === baselineVersionId.value,
  ),
)
const targetVersion = computed(() =>
  props.history.versions.find(
    (version) => version.data_version === targetVersionId.value,
  ),
)
const newestVersionsFirst = computed(() =>
  [...props.history.versions].reverse(),
)
const comparisonCompatible = computed(() => {
  const baseline = baselineVersion.value
  const target = targetVersion.value
  return (
    baseline != null &&
    target != null &&
    baseline.source_revision === target.source_revision &&
    baseline.taxonomy_version === target.taxonomy_version &&
    baseline.quality_policy_version === target.quality_policy_version
  )
})

const countFormat = new Intl.NumberFormat('zh-CN')
const ratioFormat = new Intl.NumberFormat('zh-CN', {
  style: 'percent',
  maximumFractionDigits: 1,
})
const pointFormat = new Intl.NumberFormat('zh-CN', {
  maximumFractionDigits: 1,
  signDisplay: 'always',
})

function shortVersion(version: ServingVersionSnapshot): string {
  return version.data_version.replace(/^data-/, '').slice(0, 8)
}

function formatDate(value: string): string {
  return new Intl.DateTimeFormat('zh-CN', {
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    timeZone: 'Asia/Shanghai',
  }).format(new Date(value))
}

function formatSourceSnapshot(version: ServingVersionSnapshot): string {
  return version.source_snapshot_generated_at
    ? formatDate(version.source_snapshot_generated_at)
    : '未记录'
}

function formatValue(
  snapshot: ServingVersionSnapshot,
  metric: (typeof comparisonMetrics)[number],
): string {
  const value = snapshot[metric.key]
  if (value == null) return '未记录'
  return metric.unit === 'ratio'
    ? ratioFormat.format(value)
    : countFormat.format(value)
}

function formatDelta(metric: (typeof comparisonMetrics)[number]): string {
  const baseline = baselineVersion.value
  const target = targetVersion.value
  if (!baseline || !target) return '—'
  const baselineValue = baseline[metric.key]
  const targetValue = target[metric.key]
  if (baselineValue == null || targetValue == null) return '—'
  const delta = targetValue - baselineValue
  if (metric.unit === 'ratio') {
    return `${pointFormat.format(delta * 100)} 个百分点`
  }
  return new Intl.NumberFormat('zh-CN', {
    signDisplay: 'always',
    maximumFractionDigits: 0,
  }).format(delta)
}
</script>

<template>
  <section class="version-history" aria-labelledby="version-history-heading">
    <div class="section-heading">
      <div>
        <p class="eyebrow">Version comparison</p>
        <h2 id="version-history-heading">数据资产如何逐版成熟</h2>
        <p>
          比较不可变发布版本中的分析覆盖、证据与运营质量；这里描述生产资产，不解释为生态趋势。
        </p>
      </div>
      <span class="version-history__count">
        {{ history.versions.length }} 个已校验版本
      </span>
    </div>

    <div class="version-comparison panel">
      <div class="version-comparison__controls">
        <label>
          <span>基线版本</span>
          <select v-model="baselineVersionId">
            <option
              v-for="version in history.versions"
              :key="version.data_version"
              :value="version.data_version"
            >
              来源 {{ formatSourceSnapshot(version) }} · 结果
              {{ formatDate(version.generated_at) }} · {{ shortVersion(version) }}
            </option>
          </select>
        </label>
        <span aria-hidden="true">→</span>
        <label>
          <span>目标版本</span>
          <select v-model="targetVersionId">
            <option
              v-for="version in history.versions"
              :key="version.data_version"
              :value="version.data_version"
            >
              来源 {{ formatSourceSnapshot(version) }} · 结果
              {{ formatDate(version.generated_at) }} · {{ shortVersion(version) }}
            </option>
          </select>
        </label>
      </div>

      <div
        class="comparison-status"
        :class="{ 'comparison-status--warning': !comparisonCompatible }"
        role="status"
      >
        {{
          comparisonCompatible
            ? '来源 revision、Taxonomy 与质量策略一致，可进行同口径比较。'
            : '两个版本的来源或规则不同，只能查看数值，不能直接解释变化。'
        }}
      </div>

      <div class="version-comparison__table">
        <table>
          <thead>
            <tr>
              <th scope="col">指标</th>
              <th scope="col">基线</th>
              <th scope="col">目标</th>
              <th scope="col">变化</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="metric in comparisonMetrics" :key="metric.key">
              <th scope="row">{{ metric.label }}</th>
              <td>{{ baselineVersion ? formatValue(baselineVersion, metric) : '—' }}</td>
              <td>{{ targetVersion ? formatValue(targetVersion, metric) : '—' }}</td>
              <td>{{ formatDelta(metric) }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <div
      class="version-ledger panel"
      role="region"
      aria-label="数据版本历史表格"
      tabindex="0"
    >
      <table>
        <thead>
          <tr>
            <th scope="col">来源快照</th>
            <th scope="col">结果生成</th>
            <th scope="col">数据版本</th>
            <th scope="col">正式分析</th>
            <th scope="col">声明 / 证据</th>
            <th scope="col">来源快照</th>
            <th scope="col">链接覆盖</th>
            <th scope="col">规则版本</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="version in newestVersionsFirst" :key="version.data_version">
            <td>{{ formatSourceSnapshot(version) }}</td>
            <td>{{ formatDate(version.generated_at) }}</td>
            <td>
              <code>{{ shortVersion(version) }}</code>
              <span v-if="version.data_version === history.current_data_version">
                当前
              </span>
            </td>
            <td>
              {{ version.analyzed_project_count }} / {{ version.project_count }}
              <small>{{ ratioFormat.format(version.analysis_coverage) }}</small>
            </td>
            <td>{{ version.claim_count }} / {{ version.evidence_count }}</td>
            <td>
              {{
                version.evidence_snapshot_coverage == null
                  ? '未记录'
                  : ratioFormat.format(version.evidence_snapshot_coverage)
              }}
            </td>
            <td>{{ ratioFormat.format(version.link_check_coverage) }}</td>
            <td>
              Taxonomy {{ version.taxonomy_version }}
              <small>{{ version.quality_policy_version }}</small>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <details class="version-history__limitations panel">
      <summary>查看版本比较的解释边界</summary>
      <ul>
        <li v-for="limitation in history.limitations" :key="limitation">
          {{ limitation }}
        </li>
      </ul>
    </details>
  </section>
</template>

<style scoped>
.version-history {
  display: grid;
  gap: 18px;
}

.version-history__count {
  color: var(--ink-faint);
  font-family: var(--font-mono);
  font-size: 11px;
}

.version-comparison {
  overflow: hidden;
}

.version-comparison__controls {
  display: flex;
  gap: 16px;
  align-items: end;
  padding: 22px;
  border-bottom: 1px solid var(--line);
}

.version-comparison__controls label {
  display: grid;
  flex: 1;
  gap: 7px;
}

.version-comparison__controls label span {
  color: var(--ink-faint);
  font-size: 11px;
}

.version-comparison__controls select {
  min-width: 0;
  padding: 10px 12px;
  border: 1px solid var(--line-strong);
  border-radius: 6px;
  background: var(--surface);
  color: var(--ink);
}

.comparison-status {
  padding: 12px 22px;
  border-bottom: 1px solid var(--line);
  background: var(--blue-soft);
  color: var(--ink-soft);
  font-size: 12px;
}

.comparison-status--warning {
  background: var(--gold-soft);
}

.version-comparison__table,
.version-ledger {
  overflow-x: auto;
}

.version-comparison table,
.version-ledger table {
  width: 100%;
  border-collapse: collapse;
  white-space: nowrap;
}

.version-comparison th,
.version-comparison td,
.version-ledger th,
.version-ledger td {
  padding: 12px 18px;
  border-bottom: 1px solid var(--line);
  text-align: left;
}

.version-comparison thead th,
.version-ledger thead th {
  color: var(--ink-faint);
  font-size: 11px;
  font-weight: 500;
}

.version-comparison tbody th {
  font-size: 13px;
  font-weight: 600;
}

.version-comparison tbody td,
.version-ledger tbody td {
  color: var(--ink-soft);
  font-family: var(--font-mono);
  font-size: 11px;
}

.version-comparison tbody td:last-child {
  color: var(--blue);
  font-weight: 700;
}

.version-ledger {
  padding: 8px 0;
}

.version-ledger td:nth-child(3) span {
  margin-left: 7px;
  padding: 2px 5px;
  border-radius: 3px;
  background: var(--blue-soft);
  color: var(--blue);
  font-family: var(--font-sans);
}

.version-ledger small {
  display: block;
  margin-top: 3px;
  color: var(--ink-faint);
  font-family: var(--font-sans);
}

.version-history__limitations {
  padding: 18px 22px;
}

.version-history__limitations summary {
  cursor: pointer;
  font-weight: 650;
}

.version-history__limitations ul {
  display: grid;
  gap: 8px;
  margin-bottom: 0;
  color: var(--ink-soft);
}

@media (max-width: 680px) {
  .version-comparison__controls {
    display: grid;
  }

  .version-comparison__controls > span {
    display: none;
  }
}
</style>
