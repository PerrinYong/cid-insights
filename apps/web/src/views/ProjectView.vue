<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'

import EvidenceBadge from '@/components/data/EvidenceBadge.vue'
import StatusPill from '@/components/data/StatusPill.vue'
import { projectSummaries } from '@/data/framework-demo'

const route = useRoute()
const project = computed(
  () =>
    projectSummaries.find((projectSummary) => projectSummary.id === route.params.id) ??
    projectSummaries[0],
)
</script>

<template>
  <div class="page project-detail">
    <header class="project-hero">
      <div>
        <p class="eyebrow">Project analysis / {{ project.collectedOn }}</p>
        <h1>{{ project.name }}</h1>
        <p>{{ project.summary }}</p>
        <div class="project-hero__meta">
          <span>{{ project.domain }}</span>
          <span>{{ project.form }}</span>
          <span>{{ project.aiRole }}</span>
          <StatusPill :state="project.analysisState" />
        </div>
      </div>
      <div class="project-hero__actions">
        <button class="button button--primary" type="button">访问产品 ↗</button>
        <button class="button" type="button">查看源码 ↗</button>
      </div>
    </header>

    <section class="project-facts">
      <div><span>开发者</span><strong>示例开发者</strong></div>
      <div><span>项目状态</span><strong>{{ project.status }}</strong></div>
      <div><span>分析日期</span><strong>2026-07-29</strong></div>
      <div><span>证据覆盖率</span><strong>92%</strong></div>
    </section>

    <div class="project-layout">
      <article class="project-story">
        <section>
          <p class="eyebrow">Problem</p>
          <h2>它解决什么问题</h2>
          <p>
            知识工作者希望在不把私人文件上传到第三方服务的情况下，自动完成整理、归类与重复处理任务。
          </p>
        </section>
        <section>
          <p class="eyebrow">Users & context</p>
          <h2>谁会使用它</h2>
          <p>需要处理大量本地文件、重视数据边界，同时愿意使用自动化工作流的个人与小团队。</p>
        </section>
        <section>
          <p class="eyebrow">Product mechanism</p>
          <h2>产品如何完成任务</h2>
          <ol>
            <li><span>01</span>用户选择本地目录并描述目标。</li>
            <li><span>02</span>Agent 把目标拆成可观察的任务队列。</li>
            <li><span>03</span>每一步都在本地执行，并保留确认与撤销入口。</li>
          </ol>
        </section>
        <section class="highlight-section">
          <p class="eyebrow">Why it matters</p>
          <h2>{{ project.whyItMatters }}</h2>
        </section>
        <section>
          <p class="eyebrow">Reusable patterns</p>
          <h2>值得独立开发者借鉴</h2>
          <ul>
            <li v-for="takeaway in project.takeaways" :key="takeaway">{{ takeaway }}</li>
          </ul>
        </section>
      </article>

      <aside class="evidence-rail">
        <section class="panel">
          <p class="eyebrow">Evidence</p>
          <h3>事实与推断</h3>
          <div class="evidence-item">
            <EvidenceBadge state="verified" label="已验证事实" />
            <p>支持 Windows、macOS 和 Linux。</p>
            <a href="#">官网功能页 ↗</a>
          </div>
          <div class="evidence-item">
            <EvidenceBadge state="code" label="代码证据" />
            <p>仓库配置显示使用 Tauri 构建桌面端。</p>
            <a href="#">仓库配置 ↗</a>
          </div>
          <div class="evidence-item">
            <EvidenceBadge state="inference" label="分析推断 · 82%" />
            <p>主要用户可能是需要批量文件处理的知识工作者。</p>
            <a href="#">查看依据</a>
          </div>
        </section>

        <section class="panel evidence-rail__version">
          <h3>分析版本</h3>
          <dl>
            <div><dt>Schema</dt><dd>2.0</dd></div>
            <div><dt>Prompt</dt><dd>project-research-2.0</dd></div>
            <div><dt>Taxonomy</dt><dd>2026.1</dd></div>
            <div><dt>审核状态</dt><dd>自动校验通过</dd></div>
          </dl>
        </section>
      </aside>
    </div>
  </div>
</template>

<style scoped>
.project-detail {
  max-width: 1220px;
  margin-inline: auto;
}

.project-hero {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: 30px;
  align-items: end;
  padding: 56px 0 34px;
  border-bottom: 1px solid var(--line-strong);
}

.project-hero h1 {
  margin-bottom: 14px;
  font-size: clamp(42px, 6vw, 72px);
  font-weight: 580;
}

.project-hero > div:first-child > p:not(.eyebrow) {
  max-width: 820px;
  color: var(--ink-soft);
  font-size: 18px;
}

.project-hero__meta,
.project-hero__actions {
  display: flex;
  flex-wrap: wrap;
  gap: 14px;
  align-items: center;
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
  grid-template-columns: minmax(0, 1fr) 350px;
  gap: 52px;
  align-items: start;
}

.project-story {
  display: grid;
  gap: 0;
}

.project-story > section {
  padding: 34px 0;
  border-bottom: 1px solid var(--line);
}

.project-story h2 {
  margin-bottom: 12px;
  font-size: 27px;
}

.project-story > section > p:last-child,
.project-story li {
  color: var(--ink-soft);
  font-size: 16px;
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
  padding: 18px;
  background: var(--surface);
}

.project-story ol span {
  color: var(--blue);
  font-family: var(--font-mono);
}

.highlight-section {
  padding-inline: 28px !important;
  border-left: 3px solid var(--blue);
  background: var(--blue-soft);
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
  display: flex;
  justify-content: space-between;
  padding: 8px 0;
  border-top: 1px solid var(--line);
  font-size: 12px;
}

.evidence-rail__version dt {
  color: var(--ink-faint);
}

.evidence-rail__version dd {
  font-family: var(--font-mono);
}

@media (max-width: 900px) {
  .project-hero,
  .project-layout {
    grid-template-columns: 1fr;
  }

  .project-facts {
    grid-template-columns: 1fr 1fr;
  }

  .evidence-rail {
    position: static;
  }
}
</style>
