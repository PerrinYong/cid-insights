<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'

import DataLoadErrorNotice from '@/components/data/DataLoadErrorNotice.vue'
import DataLoadingNotice from '@/components/data/DataLoadingNotice.vue'
import DataScopeNotice from '@/components/data/DataScopeNotice.vue'
import EvidenceBadge from '@/components/data/EvidenceBadge.vue'
import VersionHistory from '@/components/methodology/VersionHistory.vue'
import { clearAdminToken } from '@/data/admin-auth'
import {
  formatGeneratedAt,
  loadAdminAnalysisHealth,
  loadAdminDataHealth,
  loadAdminVersionHistory,
  loadAdminPresentationCoverage,
  loadOverview,
  loadResearchCatalog,
  type AnalysisHealthMetric,
  type AnalysisHealthPayload,
  type DataHealthPayload,
  type OverviewPayload,
  type PresentationCoveragePayload,
  type ResearchCatalogPayload,
  type VersionHistoryPayload,
} from '@/data/serving'

const overview = ref<OverviewPayload>()
const router = useRouter()
const analysisHealth = ref<AnalysisHealthPayload>()
const dataHealth = ref<DataHealthPayload>()
const versionHistory = ref<VersionHistoryPayload>()
const presentationCoverage = ref<PresentationCoveragePayload>()
const researchCatalog = ref<ResearchCatalogPayload>()
const loadError = ref('')

async function loadPageData(): Promise<void> {
  loadError.value = ''
  overview.value = undefined
  analysisHealth.value = undefined
  dataHealth.value = undefined
  versionHistory.value = undefined
  presentationCoverage.value = undefined
  researchCatalog.value = undefined
  const recordError = (error: unknown): void => {
    loadError.value = error instanceof Error ? error.message : '无法读取数据版本。'
  }
  void loadOverview().then((payload) => { overview.value = payload }).catch(recordError)
  void loadAdminAnalysisHealth().then((payload) => { analysisHealth.value = payload }).catch(recordError)
  void loadAdminDataHealth().then((payload) => { dataHealth.value = payload }).catch(recordError)
  void loadAdminVersionHistory().then((payload) => { versionHistory.value = payload }).catch(recordError)
  void loadAdminPresentationCoverage().then((payload) => { presentationCoverage.value = payload }).catch(recordError)
  void loadResearchCatalog().then((payload) => { researchCatalog.value = payload }).catch(recordError)
}

onMounted(loadPageData)

async function logout(): Promise<void> {
  clearAdminToken()
  await router.replace('/')
}

function formatMetric(metric: AnalysisHealthMetric): string {
  if (metric.unit === 'ratio') {
    if (metric.denominator === 0) return '无可用样本'
    const formatter = new Intl.NumberFormat('zh-CN', {
      style: 'percent',
      maximumFractionDigits: 1,
    })
    const formatted = formatter.format(metric.value)
    if (metric.value > 0 && formatted === '0%') return '<0.1%'
    if (metric.value < 1 && formatted === '100%') {
      const precise = new Intl.NumberFormat('zh-CN', {
        style: 'percent',
        maximumFractionDigits: 2,
      }).format(metric.value)
      return precise === '100%' ? '<100%' : precise
    }
    return formatted
  }
  if (metric.unit === 'seconds') {
    return metric.value >= 60
      ? `${new Intl.NumberFormat('zh-CN', { maximumFractionDigits: 1 }).format(metric.value / 60)} 分钟`
      : `${metric.value} 秒`
  }
  return new Intl.NumberFormat('zh-CN', { maximumFractionDigits: 1 }).format(
    metric.value,
  )
}

function metricContext(metric: AnalysisHealthMetric): string {
  if (metric.unit === 'ratio' && metric.denominator === 0) {
    return '尚无符合口径的记录'
  }
  if (metric.denominator != null && metric.numerator != null) {
    return `${metric.numerator} / ${metric.denominator}`
  }
  return metric.unit === 'seconds' ? 'Agent Run 记录' : '当前正式版本'
}

function formatCompletedAt(value: string): string {
  return new Intl.DateTimeFormat('zh-CN', {
    month: 'numeric',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    timeZone: 'Asia/Shanghai',
  }).format(new Date(value))
}

function formatUsage(run: AnalysisHealthPayload['recent_runs'][number]): string {
  if (run.usage_status === 'unavailable') return '未提供'
  const tokens =
    run.total_tokens == null
      ? 'token 未提供'
      : `${new Intl.NumberFormat('zh-CN').format(run.total_tokens)} tokens`
  const cost = run.cost_usd == null ? '费用未提供' : `$${run.cost_usd.toFixed(4)}`
  const qualifier =
    run.usage_status === 'estimated'
      ? '（估算）'
      : run.usage_status === 'partial'
        ? '（部分）'
        : ''
  return `${tokens} · ${cost}${qualifier}`
}

function formatReviewStatus(
  status: AnalysisHealthPayload['recent_runs'][number]['review_status'],
): string {
  if (status === 'reviewed_corrected') return '已复核 · 有修正'
  if (status === 'reviewed_unchanged') return '已复核 · 无修改'
  if (status === 'reviewed_unknown') return '已复核 · 旧记录'
  if (status === 'metadata_corrected') return '元数据已校正'
  return '自动通过'
}

function formatAttemptHistory(run: AnalysisHealthPayload['recent_runs'][number]): string {
  if (run.attempt_history_available !== true) return '未记录'

  const parts = [`${run.attempt_count ?? 0} 次`]
  if (run.failed_attempt_count) parts.push(`失败 ${run.failed_attempt_count}`)
  if (run.interrupted_attempt_count) parts.push(`中断 ${run.interrupted_attempt_count}`)
  if (run.retry_authorization_count) parts.push(`授权 ${run.retry_authorization_count}`)
  return parts.join(' · ')
}

function formatEvidenceSnapshots(
  run: AnalysisHealthPayload['recent_runs'][number],
): string {
  if (run.snapshot_evidence_count == null) return '未记录'
  return `${run.snapshot_evidence_count} / ${run.evidence_count}`
}

function analysisContextLabel(dimension: string): string {
  if (dimension === 'agent_model') return 'Agent model'
  if (dimension === 'reasoning_effort') return '推理强度'
  if (dimension === 'service_tier') return '服务档位'
  return 'Prompt'
}

function sourceEntryUrl(
  entry: NonNullable<DataHealthPayload['unstructured_source_entries']>[number],
): string {
  const encodedPath = entry.source_path
    .split('/')
    .map((segment) => encodeURIComponent(segment))
    .join('/')
  return `https://github.com/1c7/chinese-independent-developer/blob/${encodeURIComponent(dataHealth.value?.meta.source_revision ?? '')}/${encodedPath}#L${entry.line_number}`
}

function sourceEntryLabel(
  entry: NonNullable<DataHealthPayload['unstructured_source_entries']>[number],
): string {
  if (entry.code === 'missing_project_url') return '缺少项目 URL'
  if (entry.code === 'project_missing_context') return '缺少收录上下文'
  if (entry.code === 'invalid_project_entry') return '项目条目格式无效'
  return '来源条目异常'
}

function sourceEntryReason(
  entry: NonNullable<DataHealthPayload['unstructured_source_entries']>[number],
): string {
  if (entry.code === 'missing_project_url') {
    return '上游项目链接为空，无法建立可验证的项目入口。'
  }
  if (entry.code === 'project_missing_context') {
    return '条目缺少收录日期上下文，无法确定记录边界。'
  }
  if (entry.code === 'invalid_project_entry') {
    return '项目条目格式无效，无法在不猜测字段的前提下安全解析。'
  }
  return entry.message
}
</script>

<template>
  <div class="page methodology">
    <header class="page-header">
      <div>
        <p class="eyebrow">Methodology</p>
        <h1 class="page-title">可信度不是脚注，<br />而是产品界面的一部分。</h1>
        <p class="page-lede">
          每条分析都保留来源、证据、生成上下文与审核状态；每个指标都保留时间、样本、分母和版本。
        </p>
      </div>
      <button class="button" type="button" @click="logout">退出管理员区域</button>
    </header>

    <DataLoadErrorNotice
      v-if="loadError"
      :message="loadError"
      @retry="loadPageData"
    />
    <DataLoadingNotice
      v-else-if="!overview"
      message="方法与版本信息正在准备"
    />
    <DataScopeNotice v-else :meta="overview.meta" />

    <section v-if="presentationCoverage" class="coverage-section panel">
      <div class="coverage-section__heading">
        <div>
          <p class="eyebrow">Result coverage</p>
          <h2>{{ presentationCoverage.complete ? '完整成果均有 Web 入口' : '部分成果尚未形成 Web 入口' }}</h2>
          <p>默认页面只呈现最重要的信息；这里核对每类当前正式结果是否能通过主页面、深度内容或研究详情到达。</p>
        </div>
        <strong>{{ presentationCoverage.entries.reduce((sum, item) => sum + item.surfaced, 0).toLocaleString('zh-CN') }}</strong>
      </div>
      <div class="coverage-grid">
        <RouterLink v-for="entry in presentationCoverage.entries" :key="entry.result_type" :to="entry.surface_route">
          <span>{{ entry.label }}</span><strong>{{ entry.surfaced.toLocaleString('zh-CN') }} / {{ entry.total.toLocaleString('zh-CN') }}</strong><small>{{ entry.note }}</small>
        </RouterLink>
      </div>
    </section>

    <section v-if="researchCatalog" class="research-directory">
<div class="section-heading"><div><p class="eyebrow">Complete research directory</p><h2>完整研究对象</h2><p>大规模结果按页加载，每份浏览器文档保持在载荷预算内。</p></div><RouterLink class="button" to="/analytics/research/charts">查看全部研究图表</RouterLink></div>
      <div class="research-directory__grid">
        <RouterLink v-for="collection in researchCatalog.collections" :key="collection.collection" class="panel" :to="collection.route"><strong>{{ collection.total.toLocaleString('zh-CN') }}</strong><span>{{ ({ 'metric-definitions': '指标定义', 'period-populations': '周期总体', observations: '指标观测', series: '时间序列', 'rolling-windows': '滚动窗口', comparisons: '周期比较', trends: '趋势模型' } as Record<string, string>)[collection.collection] ?? collection.collection }}</span><small>{{ collection.publication === 'browser_pages' ? `${collection.page_count} 个页面 →` : '研究存储完整保留；Web 展示公开结果 →' }}</small></RouterLink>
      </div>
    </section>

    <section class="method-grid">
      <article class="method-intro">
        <span class="method-intro__step">01</span>
        <p class="eyebrow">Agent understands</p>
        <h2>Agent 负责理解项目。</h2>
        <p>
          Codex / ChatGPT 阅读上游记录、官网、GitHub 与官方文档，形成项目问题、用户、机制、差异和可借鉴点。
        </p>
      </article>
      <article class="method-intro">
        <span class="method-intro__step">02</span>
        <p class="eyebrow">Program computes</p>
        <h2>程序负责校验与计算。</h2>
        <p>
          Schema、身份、标签和证据通过门槛后，确定性程序才计算数量、占比、变化与趋势。
        </p>
      </article>
      <article class="method-intro">
        <span class="method-intro__step">03</span>
        <p class="eyebrow">Product explains</p>
        <h2>产品负责降低理解成本。</h2>
        <p>
          结论、图表、代表项目和限制一起出现，让用户可以从整体变化回到真实项目证据。
        </p>
      </article>
    </section>

    <section class="evidence-system panel">
      <div>
        <p class="eyebrow">Evidence language</p>
        <h2>五种内容，五种语义。</h2>
        <p>界面不使用同一种视觉把所有 Agent 输出包装成事实。</p>
      </div>
      <div class="evidence-system__list">
        <div><EvidenceBadge state="verified" label="已验证事实" /><span>来源直接写明</span></div>
        <div><EvidenceBadge state="code" label="代码证据" /><span>仓库配置或代码明确提供</span></div>
        <div><EvidenceBadge state="verified" label="结构化提取" /><span>程序可可靠提取</span></div>
        <div><EvidenceBadge state="inference" label="分析推断" /><span>依据有限资料推断并显示置信度</span></div>
        <div><EvidenceBadge state="editorial" label="编辑洞察" /><span>对产品意义的解释</span></div>
      </div>
    </section>

    <section v-if="dataHealth" class="health-section" aria-labelledby="data-health-heading">
      <div class="section-heading">
        <div>
          <p class="eyebrow">Data operations</p>
          <h2 id="data-health-heading">来源、身份与链接健康</h2>
          <p>解析、项目身份与链接可达性分别使用明确口径；人工身份决策可撤销，链接按有界轮询逐步覆盖。</p>
        </div>
        <span class="health-section__version">
          {{ dataHealth.link_health_snapshot_id ?? '尚无链接快照' }}
        </span>
      </div>

      <div class="health-metrics">
        <article v-for="metric in dataHealth.metrics" :key="metric.metric_id">
          <span>{{ metric.label }}</span>
          <strong>{{ formatMetric(metric) }}</strong>
          <small>{{ metricContext(metric) }}</small>
        </article>
      </div>

      <article v-if="dataHealth.recent_link_events.length" class="panel link-events">
        <div>
          <p class="eyebrow">Confirmed transitions</p>
          <h3>最近确认的链接变化</h3>
        </div>
        <ul>
          <li v-for="event in dataHealth.recent_link_events" :key="event.event_id">
            <RouterLink :to="`/projects/${event.project_id}`">{{ event.project_name }}</RouterLink>
            <span>{{ event.kind === 'recovered' ? '已恢复' : '连续失败' }}</span>
            <time :datetime="event.occurred_at">{{ formatCompletedAt(event.occurred_at) }}</time>
          </li>
        </ul>
      </article>

      <article
        v-if="dataHealth.unstructured_source_entries?.length"
        class="panel source-issues"
        aria-labelledby="source-issues-heading"
      >
        <div class="source-issues__heading">
          <div>
            <p class="eyebrow">Unstructured source entries</p>
            <h3 id="source-issues-heading">未结构化来源项</h3>
          </div>
          <span>{{ dataHealth.unstructured_source_entries.length }} 条公开明细</span>
        </div>
        <p class="source-issues__intro">
          这些上游记录缺少建立稳定项目身份所需的信息，因此未进入项目目录。系统保留原文与位置，不补造 URL 或项目事实。
        </p>
        <ul>
          <li
            v-for="entry in dataHealth.unstructured_source_entries"
            :key="entry.issue_id"
          >
            <div class="source-issues__meta">
              <span :title="entry.code">{{ sourceEntryLabel(entry) }}</span>
              <a
                :href="sourceEntryUrl(entry)"
                target="_blank"
                rel="noreferrer"
              >
                {{ entry.source_path }}:{{ entry.line_number }} ↗
              </a>
            </div>
            <p>{{ sourceEntryReason(entry) }}</p>
            <small>{{ entry.raw_markdown_truncated ? '上游原文节选' : '上游原文' }}</small>
            <code>{{ entry.raw_markdown }}</code>
          </li>
        </ul>
        <p
          v-if="dataHealth.unstructured_source_entries_truncated"
          class="source-issues__truncated"
        >
          明细采用有界发布；完整问题列表保留在来源快照中。
        </p>
      </article>

      <details class="health-limitations panel">
        <summary>查看数据健康口径与安全边界</summary>
        <ul>
          <li v-for="limitation in dataHealth.limitations" :key="limitation">
            {{ limitation }}
          </li>
        </ul>
      </details>
    </section>

    <section v-if="analysisHealth" class="health-section" aria-labelledby="health-heading">
      <div class="section-heading">
        <div>
          <p class="eyebrow">Analysis operations</p>
          <h2 id="health-heading">Agent 分析生产健康</h2>
          <p>只统计当前正式发布、通过质量审查且输入仍然新鲜的分析资产。</p>
        </div>
        <span class="health-section__version">
          主要 Prompt {{ analysisHealth.distributions.find((item) => item.dimension === 'prompt_version')?.items[0]?.value ?? '—' }}
        </span>
      </div>

      <div class="health-metrics health-metrics--analysis">
        <article v-for="metric in analysisHealth.metrics" :key="metric.metric_id">
          <span>{{ metric.label }}</span>
          <strong>{{ formatMetric(metric) }}</strong>
          <small>{{ metricContext(metric) }}</small>
        </article>
      </div>

      <div class="health-grid">
        <article class="panel health-context">
          <div>
            <p class="eyebrow">Production context</p>
            <h3>模型与 Prompt 版本</h3>
          </div>
          <div
            v-for="distribution in analysisHealth.distributions"
            :key="distribution.dimension"
            class="health-context__group"
          >
            <span>{{ analysisContextLabel(distribution.dimension) }}</span>
            <div>
              <span v-for="item in distribution.items" :key="item.value" class="chip">
                {{ item.value }} · {{ item.count }}
              </span>
            </div>
          </div>
        </article>

        <article class="panel health-runs">
          <div>
            <p class="eyebrow">Recent published runs</p>
            <h3>最近正式分析</h3>
          </div>
          <div class="health-runs__scroll">
            <table>
              <thead>
                <tr>
                  <th>项目</th>
                  <th>完成</th>
                  <th>模型 / 推理</th>
                  <th>记录耗时</th>
                  <th>研究尝试</th>
                  <th>来源</th>
                  <th>声明 / 证据</th>
                  <th>来源快照</th>
                  <th>复核</th>
                  <th>用量</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="run in analysisHealth.recent_runs" :key="run.project_id">
                  <td>
                    <RouterLink :to="`/projects/${run.project_id}`">{{ run.project_name }}</RouterLink>
                  </td>
                  <td>{{ formatCompletedAt(run.completed_at) }}</td>
                  <td>
                    {{ run.model }} / {{ run.reasoning_effort ?? '未记录' }} /
                    {{ run.service_tier ?? '未记录' }}
                  </td>
                  <td>{{ formatMetric({ metric_id: 'duration', label: '', value: run.duration_seconds, unit: 'seconds' }) }}</td>
                  <td>{{ formatAttemptHistory(run) }}</td>
                  <td>{{ run.source_count }}</td>
                  <td>{{ run.claim_count }} / {{ run.evidence_count }}</td>
                  <td>{{ formatEvidenceSnapshots(run) }}</td>
                  <td>{{ formatReviewStatus(run.review_status) }}</td>
                  <td>{{ formatUsage(run) }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </article>
      </div>

      <details class="health-limitations panel">
        <summary>查看生产健康口径与当前缺口</summary>
        <ul>
          <li v-for="limitation in analysisHealth.limitations" :key="limitation">
            {{ limitation }}
          </li>
        </ul>
      </details>
    </section>

    <VersionHistory v-if="versionHistory" :history="versionHistory" />

    <section class="version-grid">
      <div>
        <span>数据版本</span>
        <strong>{{ overview?.meta.data_version ?? '载入中' }}</strong>
      </div>
      <div>
        <span>分析 Schema</span>
        <strong>2.0</strong>
      </div>
      <div>
        <span>Taxonomy</span>
        <strong>{{ overview?.meta.taxonomy_version ?? '载入中' }}</strong>
      </div>
      <div>
        <span>来源快照</span>
        <strong>
          {{
            overview?.meta.source_snapshot_generated_at
              ? formatGeneratedAt(overview.meta.source_snapshot_generated_at)
              : '未记录'
          }}
        </strong>
      </div>
      <div>
        <span>结果生成</span>
        <strong>
          {{ overview ? formatGeneratedAt(overview.meta.generated_at) : '载入中' }}
        </strong>
      </div>
    </section>
  </div>
</template>

<style scoped>
.coverage-section { display: grid; gap: 20px; padding: 24px; }
.coverage-section__heading { display: flex; gap: 24px; align-items: end; justify-content: space-between; }
.coverage-section__heading h2 { margin-bottom: 7px; font-size: 28px; }
.coverage-section__heading p:last-child { max-width: 760px; margin: 0; color: var(--ink-soft); }
.coverage-section__heading > strong { font-family: var(--font-mono); font-size: 48px; letter-spacing: -0.06em; }
.coverage-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 1px; background: var(--line); }
.coverage-grid a { display: grid; min-height: 116px; align-content: center; padding: 14px; background: var(--surface); }
.coverage-grid a > span { color: var(--ink-faint); font-size: 11px; }
.coverage-grid a > strong { font-family: var(--font-mono); font-size: 18px; }
.coverage-grid a > small { margin-top: 5px; color: var(--ink-soft); font-size: 10px; }
.research-directory { display: grid; gap: 14px; }
.research-directory__grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; }
.research-directory__grid a { display: grid; min-height: 140px; align-content: space-between; padding: 18px; }
.research-directory__grid strong { font-family: var(--font-mono); font-size: 31px; }
.research-directory__grid span { font-weight: 700; }
.research-directory__grid small { color: var(--blue); }

.methodology {
  max-width: 1180px;
  margin-inline: auto;
}

.method-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 1px;
  background: var(--line);
}

.method-intro {
  position: relative;
  min-height: 360px;
  padding: 28px;
  background: var(--surface);
}

.method-intro__step {
  position: absolute;
  top: 18px;
  right: 22px;
  color: var(--ink-faint);
  font-family: var(--font-mono);
  font-size: 32px;
}

.method-intro h2 {
  margin-top: 120px;
  font-size: 26px;
}

.method-intro > p:last-child {
  color: var(--ink-soft);
}

.evidence-system {
  display: grid;
  grid-template-columns: 0.8fr 1.2fr;
  gap: 60px;
  padding: 32px;
}

.evidence-system h2 {
  margin-bottom: 10px;
  font-size: 28px;
}

.evidence-system > div:first-child > p:last-child {
  color: var(--ink-soft);
}

.evidence-system__list {
  display: grid;
}

.evidence-system__list > div {
  display: grid;
  grid-template-columns: 140px 1fr;
  gap: 18px;
  align-items: center;
  padding: 12px 0;
  border-bottom: 1px solid var(--line);
  color: var(--ink-soft);
  font-size: 13px;
}

.version-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
  gap: 1px;
  background: var(--line);
}

.version-grid > div {
  display: grid;
  min-height: 110px;
  align-content: center;
  padding: 18px;
  background: var(--surface-muted);
}

.version-grid span {
  color: var(--ink-faint);
  font-size: 11px;
}

.version-grid strong {
  font-family: var(--font-mono);
  font-size: 15px;
}

.health-section {
  display: grid;
  gap: 18px;
}

.health-section__version {
  color: var(--ink-faint);
  font-family: var(--font-mono);
  font-size: 11px;
}

.health-metrics {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 1px;
  border: 1px solid var(--line);
  background: var(--line);
}

.health-metrics--analysis {
  grid-template-columns: repeat(4, minmax(0, 1fr));
}

.health-metrics article {
  display: grid;
  min-height: 135px;
  align-content: center;
  padding: 18px;
  background: var(--surface);
}

.health-metrics span,
.health-metrics small {
  color: var(--ink-faint);
  font-size: 11px;
}

.health-metrics strong {
  margin-block: 5px;
  font-size: clamp(25px, 3vw, 38px);
  font-weight: 560;
}

.health-grid {
  display: grid;
  grid-template-columns: minmax(250px, 0.34fr) minmax(0, 1fr);
  gap: 18px;
}

.health-context,
.health-runs {
  padding: 24px;
}

.link-events {
  padding: 24px;
}

.link-events h3 {
  margin-bottom: 18px;
  font-size: 22px;
}

.link-events ul {
  display: grid;
  margin: 0;
  padding: 0;
  list-style: none;
}

.link-events li {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto auto;
  gap: 18px;
  padding-block: 10px;
  border-top: 1px solid var(--line);
  font-size: 12px;
}

.link-events a {
  color: var(--blue);
  font-weight: 650;
}

.link-events span,
.link-events time {
  color: var(--ink-soft);
}

.source-issues {
  display: grid;
  gap: 16px;
  padding: 24px;
}

.source-issues__heading {
  display: flex;
  gap: 24px;
  align-items: start;
  justify-content: space-between;
}

.source-issues h3 {
  font-size: 22px;
}

.source-issues__heading > span,
.source-issues__intro,
.source-issues__truncated {
  color: var(--ink-soft);
  font-size: 12px;
}

.source-issues__heading > span {
  font-family: var(--font-mono);
  white-space: nowrap;
}

.source-issues__intro {
  max-width: 760px;
  margin: 0;
}

.source-issues ul {
  display: grid;
  margin: 0;
  padding: 0;
  list-style: none;
}

.source-issues li {
  display: grid;
  gap: 9px;
  padding-block: 16px;
  border-top: 1px solid var(--line);
}

.source-issues__meta {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  align-items: center;
  justify-content: space-between;
  font-family: var(--font-mono);
  font-size: 11px;
}

.source-issues__meta > span {
  color: var(--gold);
}

.source-issues__meta a {
  color: var(--blue);
}

.source-issues li > p {
  margin: 0;
  color: var(--ink-soft);
  font-size: 13px;
}

.source-issues li > small {
  color: var(--ink-faint);
  font-size: 10px;
}

.source-issues code {
  padding: 12px 14px;
  overflow-wrap: anywhere;
  border: 1px solid var(--line);
  background: var(--surface-muted);
  color: var(--ink);
  font-family: var(--font-mono);
  font-size: 11px;
  white-space: pre-wrap;
}

.health-context h3,
.health-runs h3 {
  margin-bottom: 18px;
  font-size: 22px;
}

.health-context__group {
  display: grid;
  gap: 8px;
  padding-block: 14px;
  border-top: 1px solid var(--line);
}

.health-context__group > span {
  color: var(--ink-faint);
  font-family: var(--font-mono);
  font-size: 10px;
  text-transform: uppercase;
}

.health-context__group > div {
  display: flex;
  flex-wrap: wrap;
  gap: 7px;
}

.health-runs__scroll {
  overflow-x: auto;
}

.health-runs table {
  width: 100%;
  border-collapse: collapse;
  white-space: nowrap;
}

.health-runs th,
.health-runs td {
  padding: 10px 12px;
  border-bottom: 1px solid var(--line);
  text-align: left;
  font-size: 12px;
}

.health-runs th {
  color: var(--ink-faint);
  font-weight: 500;
}

.health-runs td:not(:first-child) {
  color: var(--ink-soft);
  font-family: var(--font-mono);
  font-size: 11px;
}

.health-runs a {
  color: var(--blue);
  font-weight: 650;
}

.health-limitations {
  padding: 18px 22px;
}

.health-limitations summary {
  cursor: pointer;
  font-weight: 650;
}

.health-limitations ul {
  display: grid;
  gap: 8px;
  margin-bottom: 0;
  color: var(--ink-soft);
}

@media (max-width: 800px) {
  .method-grid,
  .evidence-system,
  .version-grid,
  .health-grid {
    grid-template-columns: 1fr;
  }

  .health-metrics {
    grid-template-columns: 1fr 1fr;
  }

  .health-metrics article {
    min-height: 110px;
  }

  .coverage-grid,
  .research-directory__grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

}

@media (max-width: 520px) {
  .coverage-section__heading { align-items: flex-start; flex-direction: column; }
  .coverage-grid,
  .research-directory__grid { grid-template-columns: 1fr; }
  .health-metrics {
    grid-template-columns: 1fr;
  }

  .link-events li {
    grid-template-columns: 1fr;
    gap: 4px;
  }

  .source-issues__heading {
    display: grid;
    gap: 8px;
  }
}
</style>
