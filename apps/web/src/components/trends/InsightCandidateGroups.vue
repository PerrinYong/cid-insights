<script setup lang="ts">
import { computed } from 'vue'

import type { InsightCandidate } from '@/data/serving'

type ProjectReference = { project_id: string; project_name: string }
import { topicName } from '@/content/metric-labels'
import { labelDimensionValue } from '@/taxonomy/labels'

const props = defineProps<{
  candidates: InsightCandidate[]
  projects: ProjectReference[]
  projectIndexError?: string
}>()

const dimensionOrder = [
  'delivery_mode',
  'product_form',
  'ai_role',
  'primary_domain',
]
const projectById = computed(
  () => new Map(props.projects.map((project) => [project.project_id, project])),
)
const candidateGroups = computed(() => {
  const groups = new Map<string, InsightCandidate[]>()
  for (const candidate of props.candidates) {
    const candidates = groups.get(candidate.dimension) ?? []
    candidates.push(candidate)
    groups.set(candidate.dimension, candidates)
  }
  return [...groups.entries()]
    .map(([dimension, candidates]) => ({
      dimension,
      candidates: candidates.sort(
        (left, right) =>
          Math.abs(right.metrics.share_change) -
            Math.abs(left.metrics.share_change) ||
          left.value.localeCompare(right.value),
      ),
    }))
    .sort((left, right) => {
      const leftIndex = dimensionOrder.indexOf(left.dimension)
      const rightIndex = dimensionOrder.indexOf(right.dimension)
      return (
        (leftIndex < 0 ? dimensionOrder.length : leftIndex) -
          (rightIndex < 0 ? dimensionOrder.length : rightIndex) ||
        left.dimension.localeCompare(right.dimension)
      )
    })
})
const candidateLimitations = computed(() => [
  ...new Set(props.candidates.flatMap((candidate) => candidate.limitations)),
])
const percentage = new Intl.NumberFormat('zh-CN', {
  style: 'percent',
  maximumFractionDigits: 1,
})
const percentagePoint = new Intl.NumberFormat('zh-CN', {
  maximumFractionDigits: 1,
})

function candidateTrackStyle(candidate: InsightCandidate): Record<string, string> {
  const previousShare = candidate.metrics.previous_share * 100
  const recentShare = candidate.metrics.recent_share * 100
  return {
    '--previous-share': `${previousShare}%`,
    '--recent-share': `${recentShare}%`,
    '--range-start': `${Math.min(previousShare, recentShare)}%`,
    '--range-width': `${Math.abs(recentShare - previousShare)}%`,
  }
}

function representativeProjects(candidate: InsightCandidate): ProjectReference[] {
  return candidate.representative_project_ids
    .map((projectId) => projectById.value.get(projectId))
    .filter((project): project is ProjectReference => Boolean(project))
}
</script>

<template>
  <section class="insight-candidates">
    <header class="insight-candidates__header">
      <div>
        <p class="eyebrow">初步观察</p>
        <h2>近期收录的项目有哪些变化？</h2>
        <p>
          共 {{ candidates.length }} 条初步观察，分为
          {{ candidateGroups.length }} 类。横线连接此前和近期的占比，
          下方项目均选自近期。这些变化还需更多证据确认。
        </p>
      </div>
      <dl class="comparison-key">
        <div>
          <dt>对照期</dt>
          <dd>
            {{ candidates[0]?.comparison_start }}—{{ candidates[0]?.comparison_end }}
          </dd>
        </div>
        <div>
          <dt>近期</dt>
          <dd>{{ candidates[0]?.recent_start }}—{{ candidates[0]?.recent_end }}</dd>
        </div>
      </dl>
    </header>

    <div class="insight-groups">
      <article
        v-for="group in candidateGroups"
        :key="group.dimension"
        class="panel insight-group"
      >
        <header class="insight-group__header">
          <div>
            <p class="eyebrow">两期占比对比</p>
            <h3>{{ topicName(group.dimension) }}</h3>
          </div>
          <span>{{ group.candidates.length }} 条信号</span>
        </header>
        <ol class="signal-list">
          <li
            v-for="candidate in group.candidates"
            :key="candidate.insight_id"
            class="signal-row"
          >
            <div class="signal-row__heading">
              <div>
                <span class="signal-strength">
                  {{ candidate.strength === 'moderate' ? '中等信号' : '弱信号' }}
                </span>
                <h4>{{ labelDimensionValue(candidate.dimension, candidate.value) }}</h4>
              </div>
              <strong
                class="signal-change"
                :class="{
                  'signal-change--down': candidate.direction === 'decreasing',
                }"
              >
                {{ candidate.direction === 'increasing' ? '↑' : '↓' }}
                {{
                  percentagePoint.format(
                    Math.abs(candidate.metrics.share_change) * 100,
                  )
                }}
                个百分点
              </strong>
            </div>

            <div
              class="share-track"
              :style="candidateTrackStyle(candidate)"
              role="img"
              :aria-label="`对照期占比 ${percentage.format(candidate.metrics.previous_share)}，近期占比 ${percentage.format(candidate.metrics.recent_share)}`"
            >
              <span class="share-track__range" aria-hidden="true"></span>
              <span
                class="share-track__marker share-track__marker--previous"
                aria-hidden="true"
              ></span>
              <span
                class="share-track__marker share-track__marker--recent"
                aria-hidden="true"
              ></span>
            </div>

            <dl class="share-values">
              <div>
                <dt>对照期</dt>
                <dd>
                  <strong>{{ percentage.format(candidate.metrics.previous_share) }}</strong>
                  · {{ candidate.metrics.previous_count }} /
                  {{ candidate.metrics.previous_sample_size }}
                </dd>
              </div>
              <div>
                <dt>近期</dt>
                <dd>
                  <strong>{{ percentage.format(candidate.metrics.recent_share) }}</strong>
                  · {{ candidate.metrics.recent_count }} /
                  {{ candidate.metrics.recent_sample_size }}
                </dd>
              </div>
            </dl>

            <div
              v-if="representativeProjects(candidate).length"
              class="representative-projects"
            >
              <span>近期代表项目</span>
              <div>
                <RouterLink
                  v-for="project in representativeProjects(candidate)"
                  :key="project.project_id"
                  :to="`/projects/${project.project_id}`"
                >
                  {{ project.project_name }}
                </RouterLink>
              </div>
            </div>
          </li>
        </ol>
      </article>
    </div>

    <p v-if="projectIndexError" class="project-index-error" role="status">
      趋势数字仍可用，但代表项目索引加载失败：{{ projectIndexError }}
    </p>

    <aside class="candidate-boundary">
      <div>
        <p class="eyebrow">Interpretation boundary</p>
        <h3>这些是样本内变化候选，不是完整生态趋势。</h3>
      </div>
      <ul>
        <li v-for="limitation in candidateLimitations" :key="limitation">
          {{ limitation }}
        </li>
      </ul>
    </aside>
  </section>
</template>

<style scoped>
.insight-candidates {
  display: grid;
  gap: 20px;
}

.insight-candidates__header {
  display: flex;
  gap: 32px;
  align-items: end;
  justify-content: space-between;
}

.insight-candidates__header > div {
  max-width: 720px;
}

.insight-candidates__header h2 {
  margin-bottom: 8px;
}

.insight-candidates__header p:last-child {
  margin-bottom: 0;
  color: var(--ink-soft);
}

.comparison-key {
  display: grid;
  grid-template-columns: repeat(2, auto);
  gap: 22px;
  flex: 0 0 auto;
  margin: 0;
}

.comparison-key div {
  display: grid;
  gap: 2px;
}

.comparison-key dt,
.comparison-key dd {
  margin: 0;
  color: var(--ink-faint);
  font-size: 11px;
}

.comparison-key dd {
  color: var(--ink);
  font-family: var(--font-mono);
}

.insight-groups {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
  align-items: start;
}

.insight-group {
  overflow: hidden;
}

.insight-group__header {
  display: flex;
  gap: 20px;
  align-items: center;
  justify-content: space-between;
  padding: 20px 22px 18px;
}

.insight-group__header h3 {
  margin-top: 4px;
  font-size: 22px;
}

.insight-group__header > span {
  color: var(--ink-faint);
  font-size: 11px;
}

.signal-list {
  margin: 0;
  padding: 0;
  list-style: none;
}

.signal-row {
  display: grid;
  gap: 13px;
  padding: 18px 22px 20px;
  border-top: 1px solid var(--line);
}

.signal-row__heading {
  display: flex;
  gap: 18px;
  align-items: end;
  justify-content: space-between;
}

.signal-strength {
  color: var(--ink-faint);
  font-size: 10px;
}

.signal-row h4 {
  margin-top: 3px;
  font-size: 18px;
}

.signal-change {
  color: var(--blue);
  font-family: var(--font-mono);
  font-size: 13px;
  white-space: nowrap;
}

.signal-change--down {
  color: var(--gold-strong);
}

.share-track {
  position: relative;
  height: 14px;
  margin: 2px 5px 0;
  background:
    linear-gradient(var(--line-strong), var(--line-strong)) center / 100% 1px
      no-repeat;
}

.share-track::before,
.share-track::after {
  position: absolute;
  top: 5px;
  width: 1px;
  height: 5px;
  background: var(--line-strong);
  content: '';
}

.share-track::before {
  left: 0;
}

.share-track::after {
  right: 0;
}

.share-track__range {
  position: absolute;
  top: 6px;
  left: var(--range-start);
  width: max(var(--range-width), 2px);
  height: 2px;
  background: var(--blue);
}

.share-track__marker {
  position: absolute;
  z-index: 1;
  top: 50%;
  width: 10px;
  height: 10px;
  border-radius: 50%;
  transform: translate(-50%, -50%);
}

.share-track__marker--previous {
  left: var(--previous-share);
  border: 2px solid var(--ink-soft);
  background: var(--surface);
}

.share-track__marker--recent {
  left: var(--recent-share);
  border: 2px solid var(--surface);
  background: var(--blue);
  box-shadow: 0 0 0 1px var(--blue);
}

.share-values {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
  margin: 0;
}

.share-values div {
  min-width: 0;
}

.share-values dt {
  color: var(--ink-faint);
  font-size: 10px;
}

.share-values dd {
  margin: 2px 0 0;
  color: var(--ink-soft);
  font-family: var(--font-mono);
  font-size: 11px;
}

.share-values strong {
  color: var(--ink);
  font-size: 13px;
}

.representative-projects {
  display: grid;
  gap: 7px;
  padding-top: 11px;
  border-top: 1px solid var(--line);
}

.representative-projects > span {
  color: var(--ink-faint);
  font-size: 10px;
}

.representative-projects > div {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
}

.representative-projects a {
  padding: 4px 7px;
  border: 1px solid var(--line);
  border-radius: 999px;
  color: var(--blue);
  background: var(--surface-strong);
  font-size: 10px;
}

.candidate-boundary {
  display: grid;
  grid-template-columns: minmax(220px, 0.6fr) minmax(0, 1.4fr);
  gap: 28px;
  padding: 22px 24px;
  border-top: 2px solid var(--gold);
  background: var(--surface-muted);
}

.project-index-error {
  margin: 0;
  padding: 12px 16px;
  border: 1px solid var(--gold);
  color: var(--ink-soft);
  background: var(--gold-soft);
  font-size: 12px;
}

.candidate-boundary h3 {
  margin-top: 5px;
  font-size: 19px;
}

.candidate-boundary ul {
  display: grid;
  gap: 7px;
  margin: 0;
  padding-left: 18px;
  color: var(--ink-soft);
  font-size: 12px;
}

@media (max-width: 720px) {
  .insight-candidates__header {
    align-items: flex-start;
    flex-direction: column;
  }

  .comparison-key {
    width: 100%;
    grid-template-columns: 1fr;
    gap: 8px;
  }

  .insight-groups,
  .candidate-boundary {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 420px) {
  .signal-row__heading {
    align-items: flex-start;
    flex-direction: column;
    gap: 7px;
  }
}
</style>
