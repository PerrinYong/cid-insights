<script setup lang="ts">
import { comparisonQuestion, metricName, topicName } from '@/content/metric-labels'
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useDetailHead } from '@/seo/head'
import { signalPage } from '@/seo/pages'

import DeferredAnalyticsChart from '@/components/charts/DeferredAnalyticsChart.vue'
import DataLoadErrorNotice from '@/components/data/DataLoadErrorNotice.vue'
import DataLoadingNotice from '@/components/data/DataLoadingNotice.vue'
import EvidenceGrade from '@/components/data/EvidenceGrade.vue'
import TimeScope from '@/components/data/TimeScope.vue'
import Breadcrumbs from '@/components/layout/Breadcrumbs.vue'
import SectionNav from '@/components/layout/SectionNav.vue'
import ResearchDetails from '@/components/presentation/ResearchDetails.vue'
import { loadSignal, type SignalDetailPayload } from '@/data/serving'
import { labelDimensionValue } from '@/taxonomy/labels'

const route = useRoute()
const detail = ref<SignalDetailPayload>()
const loadError = ref('')
const percentage = new Intl.NumberFormat('zh-CN', { style: 'percent', maximumFractionDigits: 1 })

async function loadPageData(): Promise<void> {
  loadError.value = ''
  detail.value = undefined
  try {
    detail.value = await loadSignal(String(route.params.insightId))
  } catch (error) {
    loadError.value = error instanceof Error ? error.message : '无法读取趋势信号详情。'
  }
}

watch(() => route.params.insightId, loadPageData, { immediate: true })

const plainConclusion = computed(() => {
  if (!detail.value) return ''
  const comparison = detail.value.comparison
  const direction = comparison.share_change_pp > 0 ? '上升' : comparison.share_change_pp < 0 ? '下降' : '基本不变'
  return `${metricName(detail.value.metric)}在近期新增收录样本中为 ${percentage.format(comparison.recent_share)}，相较对照期的 ${percentage.format(comparison.baseline_share)}${direction} ${Math.abs(comparison.share_change_pp).toFixed(1)} 个百分点。`
})

useDetailHead(
  () => detail.value?.candidate.insight_id === route.params.insightId && detail.value ? signalPage(detail.value) : undefined,
  () => loadError.value,
)
</script>

<template>
  <div class="page signal-detail">
    <SectionNav section="analytics" />
    <DataLoadErrorNotice v-if="loadError" :message="loadError" @retry="loadPageData" />
    <DataLoadingNotice v-else-if="!detail" message="正在核对信号、比较和指标口径…" />

    <template v-else>
      <Breadcrumbs :current="metricName(detail.metric)" />
      <TimeScope
        scope="trend"
        :period-start="detail.comparison.baseline_period_ids[0]"
        :period-end="detail.comparison.recent_period_ids.at(-1)"
        :sample-count="detail.comparison.recent_denominator"
        :denominator="detail.comparison.recent_denominator"
      />

      <header class="signal-hero panel">
        <div>
          <EvidenceGrade :grade="detail.candidate.evidence_grade" />
          <p class="eyebrow">{{ topicName(detail.metric.dimension ?? '研究指标') }}</p>
          <h1>{{ metricName(detail.metric) }}</h1>
          <p class="signal-hero__conclusion">{{ plainConclusion }}</p>
          <p>近期为 {{ detail.comparison.recent_period_ids[0] }} 至 {{ detail.comparison.recent_period_ids.at(-1) }}，对照期为 {{ detail.comparison.baseline_period_ids[0] }} 至 {{ detail.comparison.baseline_period_ids.at(-1) }}。</p>
          <p>读数示例：占比从 20% 变到 25%，就是增加 5 个百分点。</p>
        </div>
        <dl>
          <div><dt>近期</dt><dd>{{ percentage.format(detail.comparison.recent_share) }}</dd></div>
          <div><dt>对照期</dt><dd>{{ percentage.format(detail.comparison.baseline_share) }}</dd></div>
          <div><dt>变化</dt><dd>{{ detail.comparison.share_change_pp >= 0 ? '+' : '' }}{{ detail.comparison.share_change_pp.toFixed(1) }} 个百分点</dd></div>
        </dl>
      </header>

      <section class="meaning-grid">
        <article class="panel">
          <p class="eyebrow">这意味着什么</p>
          <h2>{{ comparisonQuestion(detail.metric.metric_id) }}</h2>
          <p>{{ detail.metric.interpretation_boundary.represents }}</p>
        </article>
        <article class="panel meaning-grid__boundary">
          <p class="eyebrow">不能说明什么</p>
          <ul><li v-for="item in detail.metric.interpretation_boundary.does_not_represent" :key="item">{{ item }}</li></ul>
        </article>
      </section>

      <section v-if="detail.representative_projects.length">
        <div class="section-heading"><div><p class="eyebrow">Representative projects</p><h2>回到真实项目理解变化</h2></div></div>
        <div class="representative-projects">
          <RouterLink v-for="project in detail.representative_projects" :key="project.project_id" class="panel" :to="`/projects/${project.project_id}`">
            <strong>{{ project.project_name }}</strong><span>查看完整项目档案 →</span>
          </RouterLink>
        </div>
      </section>

      <section v-if="detail.chart_ids.length" class="signal-charts">
        <DeferredAnalyticsChart v-for="chartId in detail.chart_ids" :key="chartId" :chart-id="chartId" />
      </section>

      <ResearchDetails title="完整比较与统计门槛" summary="样本、精度、多重比较、趋势一致性和限制">
        <div class="research-grid">
          <dl>
            <div><dt>统计频率</dt><dd>{{ detail.metric.metric_id.startsWith('iso_week.') ? '按周' : '按月' }}</dd></div>
            <div><dt>分类值</dt><dd>{{ labelDimensionValue(detail.metric.dimension ?? '', detail.metric.dimension_value ?? '') }}</dd></div>
            <div><dt>近期样本</dt><dd>{{ detail.comparison.recent_count }} / {{ detail.comparison.recent_denominator }}</dd></div>
            <div><dt>对照期样本</dt><dd>{{ detail.comparison.baseline_count }} / {{ detail.comparison.baseline_denominator }}</dd></div>
            <div><dt>q 值</dt><dd>{{ detail.comparison.q_value?.toFixed(4) ?? '不适用' }}</dd></div>
            <div><dt>可比较</dt><dd>{{ detail.comparison.comparable ? '是' : '否' }}</dd></div>
            <div><dt>精度门槛</dt><dd>{{ detail.comparison.precision_met ? '通过' : '未通过' }}</dd></div>
            <div><dt>实际幅度门槛</dt><dd>{{ detail.comparison.material_effect ? '通过' : '未通过' }}</dd></div>
          </dl>
          <div><h3>限制</h3><ul><li v-for="item in [...detail.candidate.limitations, ...detail.comparison.limitations, ...(detail.trend?.limitations ?? [])]" :key="item">{{ item }}</li></ul></div>
        </div>
      </ResearchDetails>
    </template>
  </div>
</template>

<style scoped>
.breadcrumbs { display: flex; gap: 8px; padding-top: 22px; color: var(--ink-faint); font-size: 12px; }
.breadcrumbs a { color: var(--blue); }
.signal-hero { display: grid; grid-template-columns: minmax(0, 1fr) minmax(280px, 0.4fr); gap: 40px; padding: clamp(28px, 5vw, 58px); border-top: 3px solid var(--blue); }
.signal-hero h1 { margin: 12px 0; font-size: clamp(38px, 5vw, 66px); }
.signal-hero__conclusion { max-width: 820px; color: var(--ink); font-size: 20px; }
.signal-hero > div > p:last-child { color: var(--ink-soft); }
.signal-hero dl { display: grid; margin: 0; }
.signal-hero dl > div { display: grid; align-content: center; padding: 16px; border-bottom: 1px solid var(--line); }
.signal-hero dt { color: var(--ink-faint); font-size: 11px; }
.signal-hero dd { margin: 2px 0 0; font-family: var(--font-mono); font-size: 28px; }
.meaning-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px; }
.meaning-grid article { padding: 26px; }
.meaning-grid h2 { margin-bottom: 12px; font-size: 24px; }
.meaning-grid p:last-child, .meaning-grid li { color: var(--ink-soft); }
.meaning-grid__boundary { border-top: 3px solid var(--gold); }
.representative-projects { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; }
.representative-projects a { display: grid; gap: 8px; padding: 18px; }
.representative-projects span { color: var(--blue); font-size: 12px; }
.signal-charts { display: grid; gap: 18px; }
.research-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 36px; }
.research-grid dl { margin: 0; }
.research-grid dl > div { display: grid; grid-template-columns: 150px 1fr; padding: 8px 0; border-bottom: 1px solid var(--line); }
.research-grid dt { color: var(--ink-faint); }
.research-grid dd { margin: 0; overflow-wrap: anywhere; }
.research-grid li { margin-bottom: 8px; color: var(--ink-soft); }
@media (max-width: 760px) {
  .signal-hero, .meaning-grid, .research-grid { grid-template-columns: 1fr; }
  .representative-projects { grid-template-columns: 1fr; }
}
</style>
