<script setup lang="ts">
import { choices, chosen, toggleChoice } from '@/projects/compare'
import { computed, ref, shallowRef, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useDetailHead } from '@/seo/head'
import { projectPage } from '@/seo/project-page'
import { recordOutbound } from '@/analytics'

import DataLoadErrorNotice from '@/components/data/DataLoadErrorNotice.vue'
import DataLoadingNotice from '@/components/data/DataLoadingNotice.vue'
import EvidenceBadge from '@/components/data/EvidenceBadge.vue'
import PrimaryLinkHealthNotice from '@/components/data/PrimaryLinkHealthNotice.vue'
import StatusPill from '@/components/data/StatusPill.vue'
import Breadcrumbs from '@/components/layout/Breadcrumbs.vue'
import ResearchDetails from '@/components/presentation/ResearchDetails.vue'
import ProjectTagGroups from '@/components/projects/ProjectTagGroups.vue'
import { formatReaderText, formatTargetUser } from '@/content/reader-text'
import {
  loadProject,
  toProjectSummary,
  type ProjectDetailPayload,
  type ServingProject,
} from '@/data/serving'
import { labelClaimKind, labelDimensionValue, labelSimilaritySignal } from '@/taxonomy/labels'
import type { EvidenceState } from '@/types/view-models'

const route = useRoute()
const detail = shallowRef<ProjectDetailPayload>()
const loadError = ref('')
const loading = ref(true)
let latestProjectLoadSequence = 0

const projectItem = computed<ServingProject | undefined>(() => {
  const project = detail.value?.project
  if (!project) return undefined
  const analysis = project.latest_analysis
  return {
    project_id: project.project_id,
    project_name: project.project_name,
    developer_name: project.developer_name,
    primary_url: project.primary_url,
    status: project.status,
    collected_on: project.first_collected_on,
    source_boards: project.source_boards,
    one_sentence:
      analysis?.editorial.one_sentence ?? project.source_records[0]?.project_description ?? '',
    why_it_matters: analysis?.editorial.why_it_matters,
    analysis_status: project.analysis_status,
    primary_domain: analysis?.taxonomy.primary_domain,
    primary_jtbd: analysis?.taxonomy.primary_jtbd,
    user_tags: analysis?.taxonomy.user_tags ?? [],
    usage_contexts: analysis?.problem_model.usage_contexts ?? [],
    product_forms: analysis?.product_model.product_forms ?? [],
    ai_role: analysis?.product_model.ai_role,
    delivery_modes: analysis?.product_model.delivery_mode ?? [],
    human_need_tags: analysis?.taxonomy.human_need_tags ?? [],
    technical_domain_tags: analysis?.taxonomy.technical_domain_tags ?? [],
    technical_layer_tags: analysis?.taxonomy.technical_layer_tags ?? [],
    technology_tags: analysis?.taxonomy.technology_tags ?? [],
    pricing_models: analysis?.business_and_technology.pricing_model ?? [],
    monetization_status: analysis?.business_and_technology.commercial_model?.monetization_status,
    open_source: analysis?.business_and_technology.open_source,
    evidence_coverage: analysis?.quality.evidence_coverage,
    capability_tags: analysis?.taxonomy.capability_tags ?? [],
    key_takeaways: analysis?.editorial.key_takeaways ?? [],
    evidence_count: project.evidence?.evidence.length ?? 0,
    inference_count:
      analysis?.claims.filter((claim) => claim.kind === 'reasoned_inference').length ?? 0,
    analysis_agent: project.analysis_run?.agent,
    analysis_model: project.analysis_run?.model,
    analysis_prompt_version: project.analysis_run?.prompt_version,
  }
})
const summary = computed(() =>
  projectItem.value ? toProjectSummary(projectItem.value) : undefined,
)
const primaryLinkHealth = computed(() => {
  const detailedHealth = detail.value?.project.primary_link_health
  if (detailedHealth) return detailedHealth
  return { status: 'not_checked' as const }
})
const primaryLinkIsSafe = computed(() => primaryLinkHealth.value.status !== 'unsafe')
const primaryLinkLabel = computed(() => {
  if (projectItem.value?.status === 'closed') return '查看历史入口 ↗'
  if (primaryLinkHealth.value.status === 'confirmed_unreachable') return '尝试访问 ↗'
  return '访问产品 ↗'
})
const analysis = computed(() => detail.value?.project.latest_analysis)
const evidence = computed(() => detail.value?.project.evidence?.evidence ?? [])
const relatedProjects = computed(() =>
  (detail.value?.similar_projects ?? [])
    .map((similarity) => ({
      similarity,
      project: {
        project_id: similarity.similar_project_id,
        project_name: similarity.similar_project_name ?? '相关项目',
      },
    }))
)

function evidenceState(kind: string): EvidenceState {
  if (kind === 'code_fact') return 'code'
  if (kind === 'reasoned_inference') return 'inference'
  if (kind === 'editorial_interpretation') return 'editorial'
  return 'verified'
}

function evidenceUrl(evidenceIds: string[]): string | undefined {
  return evidence.value.find((item) => evidenceIds.includes(item.evidence_id))?.source_url
}

function commercialStatusLabel(value: string): string {
  return labelDimensionValue('monetization_status', value)
}

async function loadCurrentProject(): Promise<void> {
  const loadSequence = ++latestProjectLoadSequence
  loading.value = true
  loadError.value = ''
  detail.value = undefined
  const projectId = String(route.params.id)
  try {
    const loadedDetail = await loadProject(projectId)
    if (loadSequence !== latestProjectLoadSequence) return
    detail.value = loadedDetail
  } catch (error) {
    if (loadSequence !== latestProjectLoadSequence) return
    loadError.value = error instanceof Error ? error.message : '无法读取项目。'
  } finally {
    if (loadSequence === latestProjectLoadSequence) {
      loading.value = false
    }
  }
}

watch(() => route.params.id, loadCurrentProject, { immediate: true })

useDetailHead(
  () => projectItem.value?.project_id === route.params.id && detail.value ? projectPage(detail.value.project) : undefined,
  () => loadError.value,
)
</script>

<template>
  <div class="page project-detail">
    <DataLoadingNotice v-if="loading" message="正在读取项目与证据…" />
    <DataLoadErrorNotice
      v-else-if="loadError"
      :message="loadError"
      @retry="loadCurrentProject"
    />

    <template v-if="projectItem && summary">
      <Breadcrumbs :current="projectItem.project_name" />
      <header class="project-hero">
        <div>
          <p class="eyebrow">收录于 {{ projectItem.collected_on ?? '日期未知' }}</p>
          <h1>{{ projectItem.project_name }}</h1>
          <p>{{ projectItem.one_sentence || '上游未提供项目说明。' }}</p>
          <div class="project-hero__meta">
            <span>开发者 {{ projectItem.developer_name }}</span>
            <span>{{ summary.status }}</span>
            <span>{{ summary.domain }}</span>
            <span>{{ summary.form }}</span>
            <span>AI 的作用 · {{ summary.aiRole }}</span>
            <StatusPill :state="summary.analysisState" />
          </div>
        </div>
        <div class="project-hero__actions">
          <div class="project-hero__buttons">
            <button class="button" :aria-pressed="chosen(projectItem.project_id)" :disabled="choices.length === 3 && !chosen(projectItem.project_id)"
              @click="toggleChoice(projectItem.project_id, projectItem.project_name)">{{ chosen(projectItem.project_id) ? '移出对比' : '加入对比' }}</button>
            <a
              v-if="primaryLinkIsSafe"
              class="button button--primary"
              :href="projectItem.primary_url"
              @click="recordOutbound($event, 'project')"
              target="_blank"
              rel="noreferrer"
            >
              {{ primaryLinkLabel }}
            </a>
            <button v-else class="button button--disabled" type="button" disabled>
              已阻止不安全地址
            </button>
            <a
              v-if="analysis?.identity.repository_url"
              class="button"
              :href="analysis.identity.repository_url"
              @click="recordOutbound($event, 'project')"
              target="_blank"
              rel="noreferrer"
            >
              查看源码 ↗
            </a>
          </div>
          <PrimaryLinkHealthNotice :health="primaryLinkHealth" />
        </div>
      </header>

      <div
        v-if="projectItem.analysis_status === 'stale'"
        class="data-notice data-notice--warning"
        role="status"
      >
        公开资料已有变化。以下分析基于旧资料，当前统计未计入这份分析。
      </div>

      <section v-if="analysis" class="takeaways panel">
        <div>
          <h2>为什么值得关注？</h2>
          <p>{{ formatReaderText(analysis.editorial.why_it_matters) }}</p>
        </div>
        <div v-if="analysis.editorial.key_takeaways.length">
          <h2>可以借鉴什么？</h2>
          <ul>
            <li v-for="item in analysis.editorial.key_takeaways" :key="item">{{ formatReaderText(item) }}</li>
          </ul>
        </div>
        <nav aria-label="项目阅读目录">
          <RouterLink to="#problem">用户痛点</RouterLink>
          <RouterLink to="#workflow">产品流程</RouterLink>
          <RouterLink v-if="analysis.business_and_technology.commercial_model" to="#business">收费与成本</RouterLink>
          <RouterLink v-if="analysis.business_and_technology.technical_implementation" to="#technology">技术实现</RouterLink>
          <RouterLink to="#limits">局限与风险</RouterLink>
          <RouterLink to="#evidence">核对来源</RouterLink>
        </nav>
      </section>

      <details class="panel project-tag-overview">
        <summary>查看项目标签、分析日期与证据覆盖率</summary>
        <section class="project-facts">
          <div><span>开发者</span><strong>{{ projectItem.developer_name }}</strong></div>
          <div><span>项目状态</span><strong>{{ summary.status }}</strong></div>
          <div>
            <span>分析日期</span>
            <strong>{{ analysis?.analyzed_at.slice(0, 10) ?? '待分析' }}</strong>
          </div>
          <div>
            <span>证据覆盖率</span>
            <strong>
                {{
                  projectItem.evidence_coverage == null
                    ? '待分析'
                    : `${Math.round(projectItem.evidence_coverage * 100)}%`
                }}
            </strong>
          </div>
        </section>
        <ProjectTagGroups :project="projectItem" />
      </details>

      <div v-if="analysis" class="project-layout">
        <article class="project-story">
          <section id="problem" tabindex="-1">
            <h2>它解决什么问题</h2>
            <ul>
              <li v-for="painPoint in analysis.problem_model.pain_points" :key="painPoint">
                {{ formatReaderText(painPoint) }}
              </li>
            </ul>
            <ResearchDetails title="用户任务、使用场景与现有替代" summary="进一步理解问题发生在哪里，以及用户原本怎样完成任务">
              <div class="problem-groups">
                <div><h3>要完成的任务</h3><ul><li v-for="item in analysis.problem_model.jobs_to_be_done" :key="item">{{ formatReaderText(item) }}</li></ul></div>
                <div><h3>使用场景</h3><ul><li v-for="item in analysis.problem_model.usage_contexts" :key="item">{{ formatReaderText(item) }}</li></ul></div>
                <div><h3>现有替代方式</h3><ul><li v-for="item in analysis.problem_model.existing_alternatives" :key="item">{{ formatReaderText(item) }}</li></ul></div>
              </div>
            </ResearchDetails>
          </section>
          <section v-if="relatedProjects.length">
            <h2>相似项目</h2>
            <div class="related-projects">
              <RouterLink
                v-for="{ similarity, project } in relatedProjects"
                :key="project.project_id"
                :to="`/projects/${project.project_id}`"
              >
                <strong>{{ project.project_name }}</strong>
                <span>{{ Math.round(similarity.score * 100) }}% 匹配</span>
                <small>
                  {{ similarity.shared_signals.map(labelSimilaritySignal).join(' · ') }}
                </small>
              </RouterLink>
            </div>
          </section>
          <section>
            <h2>谁会使用它</h2>
            <ul>
              <li v-for="targetUser in analysis.problem_model.target_users" :key="targetUser">
                {{ formatTargetUser(targetUser) }}
              </li>
            </ul>
          </section>
          <section v-if="analysis.business_and_technology.business_perspective">
            <h2>现实问题与需求来源</h2>
            <p>
              {{
                analysis.business_and_technology.business_perspective.real_world_problem ??
                analysis.business_and_technology.business_perspective.value_proposition
              }}
            </p>
            <ul>
              <li
                v-for="origin in analysis.business_and_technology.business_perspective
                  .demand_origins ?? []"
                :key="origin"
              >
                {{ formatReaderText(origin) }}
              </li>
              <li v-for="need in analysis.taxonomy.human_need_tags ?? []" :key="need">
                用户需求：{{ labelDimensionValue('human_need', need) }}
              </li>
            </ul>
            <div class="perspective-grid">
              <div><h3>为什么会采用</h3><ul><li v-for="item in analysis.business_and_technology.business_perspective.adoption_drivers" :key="item">{{ formatReaderText(item) }}</li></ul></div>
              <div><h3>为什么会持续使用</h3><ul><li v-for="item in analysis.business_and_technology.business_perspective.retention_mechanisms" :key="item">{{ formatReaderText(item) }}</li></ul></div>
              <div><h3>如何触达用户</h3><ul><li v-for="item in analysis.business_and_technology.business_perspective.distribution_channels" :key="item">{{ formatReaderText(item) }}</li></ul></div>
              <div><h3>业务风险</h3><ul><li v-for="item in analysis.business_and_technology.business_perspective.business_risks" :key="item">{{ formatReaderText(item) }}</li></ul></div>
            </div>
          </section>
          <section v-if="analysis.business_and_technology.commercial_model" class="commercial-section" id="business" tabindex="-1">
            <h2>它可能如何形成可持续业务</h2>
            <div class="commercial-status"><span>商业化状态</span><strong>{{ commercialStatusLabel(analysis.business_and_technology.commercial_model.monetization_status) }}</strong></div>
            <div class="commercial-grid">
              <div><h3>收入逻辑</h3><ul><li v-for="item in analysis.business_and_technology.commercial_model.revenue_logic" :key="item">{{ formatReaderText(item) }}</li></ul></div>
              <div><h3>定价策略</h3><ul><li v-for="item in analysis.business_and_technology.commercial_model.pricing_strategy" :key="item">{{ formatReaderText(item) }}</li></ul></div>
              <div><h3>主要成本</h3><ul><li v-for="item in analysis.business_and_technology.commercial_model.cost_drivers" :key="item">{{ formatReaderText(item) }}</li></ul></div>
              <div><h3>规模化约束</h3><ul><li v-for="item in analysis.business_and_technology.commercial_model.scalability_constraints" :key="item">{{ formatReaderText(item) }}</li></ul></div>
            </div>
          </section>
          <section id="workflow" tabindex="-1">
            <h2>产品如何完成任务</h2>
            <ol>
              <li v-for="(step, index) in analysis.product_model.workflow" :key="step">
                <span>{{ String(index + 1).padStart(2, '0') }}</span>
                {{ formatReaderText(step) }}
              </li>
            </ol>
            <div class="product-mechanics">
              <div><h3>核心能力</h3><ul><li v-for="item in analysis.product_model.core_capabilities" :key="item">{{ formatReaderText(item) }}</li></ul></div>
              <div><h3>平台与产品形态</h3><ul><li v-for="item in [...analysis.product_model.product_forms, ...analysis.product_model.platforms]" :key="item">{{ labelDimensionValue('product_form', item) }}</li></ul></div>
              <div><h3>交付与隐私</h3><ul><li v-for="item in [...analysis.product_model.delivery_mode.map((value) => labelDimensionValue('delivery_mode', value)), ...analysis.product_model.privacy_characteristics]" :key="item">{{ formatReaderText(item) }}</li></ul></div>
            </div>
          </section>
          <section id="technology" tabindex="-1" v-if="analysis.business_and_technology.technical_implementation">
            <h2>它解决了什么技术问题？</h2>
            <p>
              {{
                analysis.business_and_technology.technical_implementation.technical_problem ??
                analysis.business_and_technology.technical_implementation.architecture_summary
              }}
            </p>
            <ul>
              <li
                v-for="domain in analysis.taxonomy.technical_domain_tags ?? []"
                :key="`technical-domain-${domain}`"
              >
                技术领域：{{ labelDimensionValue('technical_domain', domain) }}
              </li>
              <li
                v-for="layer in analysis.taxonomy.technical_layer_tags ?? []"
                :key="`technical-layer-${layer}`"
              >
                技术层级：{{ labelDimensionValue('technical_layer', layer) }}
              </li>
              <li
                v-for="fact in analysis.business_and_technology.technology_facts"
                :key="`technology-fact-${fact.name}-${fact.category}`"
              >
                技术事实：{{ fact.name }}
              </li>
              <li
                v-for="inference in analysis.business_and_technology.technology_inferences"
                :key="`technology-inference-${inference.name}-${inference.category}`"
              >
                技术推断：{{ inference.name }}（{{
                  Math.round(inference.confidence.value * 100)
                }}%）
              </li>
            </ul>
            <ResearchDetails title="完整技术实现" summary="系统组件、数据、AI、部署、集成与实现约束">
              <div class="technical-groups">
                <div><h3>架构摘要</h3><p>{{ analysis.business_and_technology.technical_implementation.architecture_summary }}</p></div>
                <div><h3>系统组件</h3><ul><li v-for="item in analysis.business_and_technology.technical_implementation.system_components" :key="item">{{ formatReaderText(item) }}</li></ul></div>
                <div><h3>数据与存储</h3><ul><li v-for="item in analysis.business_and_technology.technical_implementation.data_and_storage" :key="item">{{ formatReaderText(item) }}</li></ul></div>
                <div><h3>AI 实现</h3><ul><li v-for="item in analysis.business_and_technology.technical_implementation.ai_implementation" :key="item">{{ formatReaderText(item) }}</li></ul></div>
                <div><h3>部署与基础设施</h3><ul><li v-for="item in analysis.business_and_technology.technical_implementation.deployment_and_infrastructure" :key="item">{{ formatReaderText(item) }}</li></ul></div>
                <div><h3>外部集成</h3><ul><li v-for="item in analysis.business_and_technology.technical_implementation.integrations" :key="item">{{ formatReaderText(item) }}</li></ul></div>
                <div><h3>实现约束</h3><ul><li v-for="item in analysis.business_and_technology.technical_implementation.implementation_constraints" :key="item">{{ formatReaderText(item) }}</li></ul></div>
              </div>
            </ResearchDetails>
          </section>
          <section>
            <h2>它与替代方案有什么不同</h2>
            <ul><li v-for="item in analysis.differentiation.distinctive_points" :key="item">{{ formatReaderText(item) }}</li></ul>
            <ResearchDetails v-if="analysis.differentiation.comparable_projects.length" title="分析中提及的可比较项目" summary="这些名称来自项目研究，不等同于相似度模型结果">
              <ul><li v-for="item in analysis.differentiation.comparable_projects" :key="item">{{ formatReaderText(item) }}</li></ul>
            </ResearchDetails>
          </section>
          <section id="limits" tabindex="-1">
            <h2>权衡、限制与未知信息</h2>
            <ul>
              <li
                v-for="item in [
                  ...analysis.differentiation.tradeoffs,
                  ...analysis.differentiation.limitations,
                  ...analysis.quality.unknown_fields,
                ]"
                :key="item"
              >
                {{ formatReaderText(item) }}
              </li>
            </ul>
          </section>
        </article>

        <aside class="evidence-rail" id="evidence" tabindex="-1">
          <section class="panel">
            <h3>事实、推断与编辑判断</h3>
            <p>百分比表示分析时对这条判断的把握程度。点击来源可核对原文。</p>
            <div v-for="claim in analysis.claims" :key="claim.claim_id" class="evidence-item">
              <EvidenceBadge
                :state="evidenceState(claim.kind)"
                :label="`${labelClaimKind(claim.kind)} · ${Math.round(claim.confidence * 100)}%`"
              />
              <p>{{ claim.statement }}</p>
              <a
                v-if="evidenceUrl(claim.evidence_ids)"
                :href="evidenceUrl(claim.evidence_ids)"
                @click="recordOutbound($event, 'evidence')"
                target="_blank"
                rel="noreferrer"
              >
                查看来源 ↗
              </a>
            </div>
          </section>

        </aside>
      </div>

      <section v-else class="unanalysed panel">
        <p class="eyebrow">Analysis pending</p>
        <h2>这个项目尚未完成分析。</h2>
        <p>
          当前只显示上游提供的项目说明。平台不会把未经验证的推断包装成完整项目档案。
        </p>
        <blockquote>{{ projectItem.one_sentence || '上游未提供项目说明。' }}</blockquote>
      </section>
    </template>
  </div>
</template>

<style scoped>
.takeaways { display: grid; grid-template-columns: minmax(0, .85fr) minmax(0, 1.15fr); gap: 18px 5%; padding: clamp(16px, 2vw, 28px); border-left: 3px solid var(--accent); }
.takeaways h2 { margin: 0 0 10px; font-size: 19px; }
.takeaways p, .takeaways ul { margin: 0; line-height: 1.85; color: var(--ink-soft); }
.takeaways ul { padding-inline-start: 1.2em; }
.takeaways li + li { margin-top: 6px; }
.takeaways li::marker { color: var(--blue); }
.takeaways nav { grid-column: 1/-1; display: flex; flex-wrap: wrap; gap: 0 24px; border-top: 1px solid var(--line); padding-top: 10px; }
.takeaways a { display: flex; min-height: 42px; align-items: center; color: var(--blue); font-size: 14px; }
.takeaways a::after { content: '↓'; margin-left: 5px; }
.takeaways a:hover { text-decoration: underline; text-underline-offset: 4px; }
.project-tag-overview { padding: 12px 20px; }
.project-tag-overview summary { cursor: pointer; font-size: 14px; color: var(--ink-soft); }
.project-tag-overview[open] summary { margin-bottom: 16px; }
.project-facts { margin-bottom: 16px; }
.project-detail {
  max-width: 1220px;
  margin-inline: auto;
}

.project-hero {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: 30px;
  align-items: end;
  padding: 12px 0 0;
}

.project-hero h1 {
  margin-bottom: 14px;
  font-size: clamp(34px, 4vw, 52px);
  font-weight: 580;
}

.project-hero > div:first-child > p:not(.eyebrow) {
  max-width: 820px;
  color: var(--ink-soft);
  font-size: 18px;
}

.project-hero__meta,
.project-hero__buttons {
  display: flex;
  flex-wrap: wrap;
  gap: 14px;
  align-items: center;
}

.project-hero__actions {
  display: grid;
  gap: 9px;
  justify-items: end;
}

.button--disabled {
  border-color: var(--line);
  color: var(--ink-faint);
  background: var(--surface-muted);
  cursor: not-allowed;
}

.project-hero__meta {
  color: var(--ink-faint);
  font-size: 12px;
}

.project-facts {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 1px;
  background: var(--line);
}

.project-facts div {
  display: grid;
  min-height: 92px;
  align-content: center;
  padding: 16px;
  background: var(--surface-muted);
}

.project-facts span {
  color: var(--ink-faint);
  font-size: 11px;
}

.project-layout {
  display: grid;
  grid-template-columns: minmax(0, 790px) minmax(290px, 1fr);
  gap: 52px;
  align-items: start;
}

.project-story {
  min-width: 0;
  font: 18px/1.85 var(--font-reading);
  color: var(--ink-soft);
}

.project-story :is(h2, h3) {
  color: var(--ink);
  font-family: var(--font-sans);
}

.project-story h2::before {
  display: inline-block;
  content: '';
  width: 22px;
  height: 2px;
  margin-right: 10px;
  vertical-align: middle;
  background: var(--gold);
}

.project-story > section {
  padding: 34px 0;
  border-bottom: 1px solid var(--line);
}

.project-story h2 {
  margin-bottom: 12px;
  font-size: clamp(22px, 2vw, 27px);
}

.project-story li {
  margin-bottom: 8px;
  color: var(--ink-soft);
  font-size: 17px;
}

.project-story ol {
  display: grid;
  gap: 1px;
  padding: 0;
  background: var(--line);
  list-style: none;
}

.project-story ol li {
  display: grid;
  grid-template-columns: 54px 1fr;
  gap: 14px;
  margin: 0;
  padding: 18px;
  background: var(--surface);
}

.project-story ol span {
  color: var(--blue);
  font-family: var(--font-mono);
}

.perspective-grid,
.commercial-grid,
.technical-groups,
.problem-groups,
.product-mechanics {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
  margin-top: 20px;
}

.perspective-grid > div,
.commercial-grid > div,
.technical-groups > div,
.problem-groups > div,
.product-mechanics > div {
  padding: 16px;
  border: 1px solid var(--line);
  border-radius: var(--radius-sm);
  background: var(--surface);
}

.perspective-grid h3,
.commercial-grid h3,
.technical-groups h3,
.problem-groups h3,
.product-mechanics h3 {
  margin-bottom: 8px;
  font-size: 15px;
}

.perspective-grid ul,
.commercial-grid ul,
.technical-groups ul,
.problem-groups ul,
.product-mechanics ul {
  margin-bottom: 0;
  padding-left: 18px;
}

.commercial-section {
  padding-inline: 24px !important;
  border-left: 3px solid var(--gold);
  background: var(--gold-soft);
}

.commercial-status {
  display: flex;
  gap: 16px;
  align-items: baseline;
  justify-content: space-between;
  padding: 12px 0;
  border-block: 1px solid var(--line-strong);
}

.commercial-status span { color: var(--ink-faint); font-size: 12px; }
.commercial-status strong { font-size: 18px; }
.technical-groups { margin-top: 0; }
.technical-groups p { color: var(--ink-soft); }


.related-projects {
  display: grid;
  gap: 1px;
  background: var(--line);
}

.related-projects a {
  display: grid;
  grid-template-columns: 1fr auto;
  gap: 6px 18px;
  padding: 16px;
  color: var(--ink);
  background: var(--surface);
  text-decoration: none;
}

.related-projects span {
  color: var(--blue);
  font-family: var(--font-mono);
  font-size: 12px;
}

.related-projects small {
  grid-column: 1 / -1;
  color: var(--ink-faint);
}

.evidence-rail {
  position: sticky;
  top: 88px;
  display: grid;
  gap: 16px;
}

.evidence-rail > section {
  padding: 22px;
}

.evidence-item {
  padding: 15px 0;
  border-top: 1px solid var(--line);
}

.evidence-item p {
  margin: 8px 0 4px;
  color: var(--ink-soft);
  font-size: 13px;
}

.evidence-item a {
  color: var(--blue);
  font-size: 11px;
}

.evidence-rail__version dl,
.evidence-rail__version dd {
  margin: 0;
}

.evidence-rail__version dl > div {
  display: grid;
  grid-template-columns: 90px 1fr;
  padding: 8px 0;
  border-top: 1px solid var(--line);
  font-size: 12px;
}

.evidence-rail__version dt {
  color: var(--ink-faint);
}

.evidence-rail__version dd {
  overflow-wrap: anywhere;
  font-family: var(--font-mono);
}

.unanalysed {
  margin-top: 34px;
  padding: 34px;
}

.unanalysed p,
.unanalysed blockquote {
  color: var(--ink-soft);
}

@media (max-width: 900px) {
  .project-story { font-size: 17px; }
  .project-hero { padding-block: 0; gap: 14px; }
  .project-hero h1 { font-size: 36px; }
  .project-facts div { min-width: 0; overflow-wrap: anywhere; }
  .takeaways { grid-template-columns: 1fr; }
  .takeaways nav { gap: 0 14px; }
  .project-tag-overview { padding: 12px; }
  .project-hero,
  .project-layout {
    grid-template-columns: 1fr;
  }

  .project-facts {
    grid-template-columns: 1fr 1fr;
  }

  .project-hero__actions {
    justify-items: start;
  }

  .evidence-rail {
    position: static;
  }

  .perspective-grid,
  .commercial-grid,
  .technical-groups,
  .problem-groups,
  .product-mechanics {
    grid-template-columns: 1fr;
  }
}
</style>
