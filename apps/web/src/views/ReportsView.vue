<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

import DataLoadErrorNotice from '@/components/data/DataLoadErrorNotice.vue'
import DataLoadingNotice from '@/components/data/DataLoadingNotice.vue'
import DataScopeNotice from '@/components/data/DataScopeNotice.vue'
import ProjectCard from '@/components/projects/ProjectCard.vue'
import {
  loadMacroReportIndex,
  loadReports,
  toProjectSummary,
  type MacroReportIndexPayload,
  type ReportsPayload,
} from '@/data/serving'
import { labelDimensionValue } from '@/taxonomy/labels'

const payload = ref<ReportsPayload>()
const macroReports = ref<MacroReportIndexPayload>()
const loadError = ref('')
const report = computed(() => payload.value?.reports[0])

async function loadPageData(): Promise<void> {
  loadError.value = ''
  payload.value = undefined
  try {
    ;[payload.value, macroReports.value] = await Promise.all([
      loadReports(),
      loadMacroReportIndex(),
    ])
  } catch (error) {
    loadError.value = error instanceof Error ? error.message : '无法读取报告状态。'
  }
}

onMounted(loadPageData)

function formatDate(value?: string | null): string {
  if (!value) return '日期未知'
  return new Intl.DateTimeFormat('zh-CN', { dateStyle: 'medium' }).format(
    new Date(`${value}T00:00:00+08:00`),
  )
}

function formatPercent(value: number): string {
  return new Intl.NumberFormat('zh-CN', {
    style: 'percent',
    maximumFractionDigits: 0,
  }).format(value)
}

function reportTypeLabel(type: MacroReportIndexPayload['reports'][number]['report_type']): string {
  if (type === 'weekly') return '周报'
  if (type === 'monthly') return '月报'
  if (type === 'quarterly') return '季报'
  if (type === 'trend') return '趋势报告'
  return '专题报告'
}
</script>

<template>
  <div class="page">
    <header class="page-header">
      <div>
        <p class="eyebrow">Insights & reports</p>
        <h1 class="page-title">从经过验证的数字，读懂项目生态。</h1>
        <p class="page-lede">
          正式报告解释冻结统计，项目观察回到真实项目；模型不重新计算数字，每条结论都保留引用和限制。
        </p>
      </div>
    </header>

    <DataLoadErrorNotice
      v-if="loadError"
      :message="loadError"
      @retry="loadPageData"
    />
    <DataLoadingNotice v-else-if="!payload || !macroReports" message="正在读取已验证报告…" />
    <DataScopeNotice v-else :meta="payload.meta" />

    <template v-if="payload && macroReports">
      <section v-if="macroReports.reports.length" class="macro-report-section">
        <div class="section-heading">
          <div>
            <p class="eyebrow">Validated macro reports</p>
            <h2>正式研究报告</h2>
            <p>共 {{ macroReports.total }} 份，全部通过数字、方向、证据等级和类型化引用校验。</p>
          </div>
        </div>
        <div class="macro-report-grid">
          <RouterLink
            v-for="macroReport in macroReports.reports"
            :key="macroReport.report_id"
            class="macro-report-card panel"
            :to="`/insights/reports/${macroReport.report_id}`"
          >
            <div class="macro-report-card__meta">
              <span>{{ reportTypeLabel(macroReport.report_type) }}</span>
              <span>{{ formatDate(macroReport.period_start) }}—{{ formatDate(macroReport.period_end) }}</span>
            </div>
            <h2>{{ macroReport.title }}</h2>
            <p>{{ macroReport.executive_summary }}</p>
            <footer>
              <span>{{ macroReport.claim_count }} 条结论</span>
              <span>阅读全文与统计引用 →</span>
            </footer>
          </RouterLink>
        </div>
      </section>

      <template v-if="report">
      <div class="section-heading">
        <div>
          <p class="eyebrow">Deterministic project digest</p>
          <h2>近期项目观察</h2>
          <p>这部分由程序直接汇总已审核项目，不是宏观趋势结论。</p>
        </div>
      </div>
      <section class="report-hero panel">
        <div class="report-hero__index" aria-hidden="true">
          <span>REPORT 01</span>
          <strong>{{ report.project_count }}</strong>
          <small>VERIFIED PROJECTS</small>
        </div>
        <div class="report-hero__content">
          <p class="eyebrow">Recent verified observations</p>
          <h2>{{ report.title }}</h2>
          <p class="report-hero__summary">{{ report.summary }}</p>
          <div class="report-hero__period">
            <span>{{ formatDate(report.period_start) }} — {{ formatDate(report.period_end) }}</span>
            <span>{{ report.selection_note }}</span>
          </div>
        </div>
      </section>

      <section aria-labelledby="report-evidence-heading">
        <div class="section-heading">
          <div>
            <p class="eyebrow">Evidence ledger</p>
            <h2 id="report-evidence-heading">这份观察建立在什么上</h2>
          </div>
          <p>数字来自当前发布版本，不由模型自由生成。</p>
        </div>
        <div class="report-metrics">
          <article>
            <span>审核项目</span>
            <strong>{{ report.project_count }}</strong>
            <small>只含 approved 分析</small>
          </article>
          <article>
            <span>分析声明</span>
            <strong>{{ report.claim_count }}</strong>
            <small>{{ report.supported_claim_count }} 条已绑定证据</small>
          </article>
          <article>
            <span>声明证据覆盖率</span>
            <strong>{{ formatPercent(report.evidence_coverage) }}</strong>
            <small>{{ report.supported_claim_count }} / {{ report.claim_count }}</small>
          </article>
          <article>
            <span>覆盖主领域</span>
            <strong>{{ report.domain_distribution.items.length }}</strong>
            <small>按受控分类体系统计</small>
          </article>
        </div>
      </section>

      <section class="composition-grid" aria-labelledby="report-composition-heading">
        <div class="section-heading composition-grid__heading">
          <div>
            <p class="eyebrow">Sample composition</p>
            <h2 id="report-composition-heading">已审核样本构成</h2>
          </div>
          <p>用于理解当前报告样本，不代表市场份额。</p>
        </div>
        <article class="composition-panel panel">
          <h3>主领域</h3>
          <div
            v-for="item in report.domain_distribution.items"
            :key="item.value"
            class="composition-row"
          >
            <div>
              <span>{{ labelDimensionValue('primary_domain', item.value) }}</span>
              <strong>{{ item.count }}</strong>
            </div>
            <div class="composition-bar" aria-hidden="true">
              <span :style="{ width: `${item.share * 100}%` }"></span>
            </div>
            <small>{{ formatPercent(item.share) }}</small>
          </div>
        </article>
        <article class="composition-panel panel">
          <h3>AI 在产品中的角色</h3>
          <div
            v-for="item in report.ai_role_distribution.items"
            :key="item.value"
            class="composition-row"
          >
            <div>
              <span>{{ labelDimensionValue('ai_role', item.value) }}</span>
              <strong>{{ item.count }}</strong>
            </div>
            <div class="composition-bar composition-bar--gold" aria-hidden="true">
              <span :style="{ width: `${item.share * 100}%` }"></span>
            </div>
            <small>{{ formatPercent(item.share) }}</small>
          </div>
        </article>
      </section>

      <section aria-labelledby="report-projects-heading">
        <div class="section-heading">
          <div>
            <p class="eyebrow">Project evidence</p>
            <h2 id="report-projects-heading">回到真实项目</h2>
          </div>
          <p>每个项目都可继续下钻到事实、推断和公开来源。</p>
        </div>
        <div class="report-projects">
          <ProjectCard
            v-for="project in report.projects"
            :key="project.project_id"
            :project="toProjectSummary(project)"
          />
        </div>
      </section>

      <section class="report-method panel" aria-labelledby="report-method-heading">
        <div>
          <p class="eyebrow">Reading boundary</p>
          <h2 id="report-method-heading">如何阅读这份观察</h2>
          <p>
            这里发布的是“已审核项目观察”，不是增长报告。只有达到最低样本门槛的审核结果才会形成报告。
          </p>
          <RouterLink class="text-link" to="/data">查看完整方法与数据口径 →</RouterLink>
        </div>
        <ol>
          <li v-for="limitation in report.limitations" :key="limitation">{{ limitation }}</li>
        </ol>
      </section>
      </template>
    </template>

    <section v-if="payload && macroReports && !report" class="report-empty panel">
      <div>
        <p class="eyebrow">Evidence before narrative</p>
        <h2>审核样本尚未达到报告发布门槛。</h2>
        <p>
          当前需要至少 {{ payload.minimum_projects_per_report }}
          个通过质量审查的项目分析。达到门槛后，程序会自动生成首份近期项目观察。
        </p>
        <RouterLink class="button button--primary" to="/data">查看发布方法</RouterLink>
      </div>
    </section>
  </div>
</template>

<style scoped>
.macro-report-section { display: grid; gap: 16px; }
.macro-report-grid { display: grid; gap: 14px; }
.macro-report-card { display: grid; gap: 18px; padding: clamp(24px, 4vw, 42px); border-top: 3px solid var(--blue); }
.macro-report-card__meta, .macro-report-card footer { display: flex; gap: 16px; justify-content: space-between; color: var(--ink-faint); font-family: var(--font-mono); font-size: 11px; }
.macro-report-card h2 { max-width: 900px; margin: 0; font-size: clamp(28px, 4vw, 46px); }
.macro-report-card > p { max-width: 960px; margin: 0; color: var(--ink-soft); }
.macro-report-card footer { padding-top: 14px; border-top: 1px solid var(--line); }
.macro-report-card footer span:last-child { color: var(--blue); font-weight: 700; }

.report-hero {
  display: grid;
  grid-template-columns: minmax(210px, 0.34fr) minmax(0, 1fr);
  min-height: 390px;
  overflow: hidden;
}

.report-hero__index {
  display: flex;
  min-height: 100%;
  flex-direction: column;
  justify-content: space-between;
  padding: clamp(24px, 4vw, 46px);
  color: #fff;
  background:
    linear-gradient(160deg, rgb(35 89 196 / 0.88), transparent 76%),
    var(--ink);
  font-family: var(--font-mono);
  font-size: 11px;
  letter-spacing: 0.08em;
}

.report-hero__index strong {
  font-family: var(--font-sans);
  font-size: clamp(74px, 10vw, 136px);
  font-weight: 500;
  letter-spacing: -0.08em;
  line-height: 0.8;
}

.report-hero__content {
  display: grid;
  align-content: center;
  padding: clamp(32px, 6vw, 80px);
}

.report-hero h2 {
  max-width: 720px;
  margin-bottom: 20px;
  font-size: clamp(38px, 5vw, 66px);
  font-weight: 620;
  line-height: 1.08;
}

.report-hero__summary {
  max-width: 760px;
  margin-bottom: 26px;
  color: var(--ink-soft);
  font-size: 17px;
}

.report-hero__period {
  display: grid;
  max-width: 760px;
  gap: 5px;
  padding-top: 16px;
  border-top: 1px solid var(--line);
  color: var(--ink-faint);
  font-family: var(--font-mono);
  font-size: 11px;
}

.report-metrics {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  border-block: 1px solid var(--line);
}

.report-metrics article {
  display: grid;
  min-height: 155px;
  align-content: center;
  padding: 22px;
}

.report-metrics article + article {
  border-left: 1px solid var(--line);
}

.report-metrics span,
.report-metrics small {
  color: var(--ink-faint);
}

.report-metrics span {
  font-family: var(--font-mono);
  font-size: 11px;
  text-transform: uppercase;
}

.report-metrics strong {
  margin-block: 5px;
  font-size: clamp(36px, 4vw, 52px);
  font-weight: 550;
  line-height: 1;
}

.composition-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 18px;
}

.composition-grid__heading {
  grid-column: 1 / -1;
}

.composition-panel {
  display: grid;
  gap: 17px;
  align-content: start;
  padding: 24px;
}

.composition-panel h3 {
  margin-bottom: 6px;
  font-size: 18px;
}

.composition-row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 50px;
  gap: 7px 14px;
  align-items: center;
}

.composition-row > div:first-child {
  display: flex;
  justify-content: space-between;
}

.composition-row small {
  grid-column: 2;
  grid-row: 1 / span 2;
  color: var(--ink-faint);
  text-align: right;
}

.composition-bar {
  height: 5px;
  overflow: hidden;
  border-radius: 999px;
  background: var(--surface-muted);
}

.composition-bar span {
  display: block;
  height: 100%;
  border-radius: inherit;
  background: var(--blue);
}

.composition-bar--gold span {
  background: var(--gold);
}

.report-projects {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 18px;
}

.report-method {
  display: grid;
  grid-template-columns: minmax(0, 0.9fr) minmax(0, 1.1fr);
  gap: clamp(28px, 6vw, 80px);
  padding: clamp(28px, 5vw, 58px);
}

.report-method h2,
.report-empty h2 {
  margin-bottom: 12px;
  font-size: clamp(28px, 3vw, 40px);
}

.report-method ol {
  display: grid;
  gap: 14px;
  margin: 0;
  padding-left: 22px;
  color: var(--ink-soft);
}

.report-empty {
  display: grid;
  min-height: 380px;
  place-items: center;
  padding: 48px;
  text-align: center;
}

.report-empty > div {
  max-width: 660px;
}

.report-empty .button {
  margin-top: 18px;
}

@media (max-width: 900px) {
  .report-hero,
  .report-method {
    grid-template-columns: 1fr;
  }

  .report-hero__index {
    min-height: 210px;
  }

  .report-projects {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 680px) {
  .report-metrics,
  .composition-grid,
  .report-projects {
    grid-template-columns: 1fr;
  }

  .composition-grid__heading {
    grid-column: 1;
  }

  .report-metrics article {
    min-height: 120px;
  }

  .report-metrics article + article {
    border-top: 1px solid var(--line);
    border-left: 0;
  }

  .report-hero__index {
    min-height: 180px;
  }

  .report-hero__index strong {
    font-size: 88px;
  }

  .report-hero__content,
  .report-empty {
    padding: 26px;
  }
}
</style>
