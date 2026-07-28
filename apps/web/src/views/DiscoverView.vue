<script setup lang="ts">
import ProjectCard from '@/components/projects/ProjectCard.vue'
import { frameworkDemoMetadata, projectSummaries } from '@/data/framework-demo'
</script>

<template>
  <div class="page">
    <header class="page-header">
      <div>
        <p class="eyebrow">Discover / 2026-07-29</p>
        <h1 class="page-title">今天新增了什么，为什么值得看？</h1>
        <p class="page-lede">
          这里消费 Agent 的项目级研究成果：真实问题、产品机制、差异、可借鉴点与证据状态。
        </p>
      </div>
      <div class="header-stats">
        <span><strong>12</strong> 新增</span>
        <span><strong>10</strong> 已分析</span>
        <span><strong>2</strong> 待复核</span>
      </div>
    </header>

    <div class="demo-notice">{{ frameworkDemoMetadata.notice }}</div>

    <section class="filter-row" aria-label="发现筛选">
      <button class="filter filter--active" type="button">今日新增 <span>12</span></button>
      <button class="filter" type="button">本周值得关注 <span>28</span></button>
      <button class="filter" type="button">新产品模式 <span>6</span></button>
      <button class="filter" type="button">弱信号 <span>4</span></button>
      <button class="filter" type="button">状态变化 <span>3</span></button>
    </section>

    <section class="project-grid">
      <ProjectCard
        v-for="project in projectSummaries"
        :key="project.id"
        :project="project"
      />
    </section>
  </div>
</template>

<style scoped>
.header-stats {
  display: flex;
  gap: 20px;
  padding: 12px 0;
}

.header-stats span {
  display: grid;
  color: var(--ink-faint);
  font-size: 11px;
}

.header-stats strong {
  color: var(--ink);
  font-family: var(--font-mono);
  font-size: 24px;
}

.filter-row {
  display: flex;
  overflow-x: auto;
  gap: 8px;
  padding-bottom: 6px;
}

.filter {
  display: inline-flex;
  min-height: 40px;
  gap: 14px;
  align-items: center;
  padding: 8px 14px;
  border: 1px solid var(--line);
  border-radius: 999px;
  color: var(--ink-soft);
  background: var(--surface);
  cursor: pointer;
  white-space: nowrap;
}

.filter span {
  font-family: var(--font-mono);
  font-size: 11px;
}

.filter--active {
  border-color: var(--ink);
  color: #fff;
  background: var(--ink);
}

.project-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 18px;
}

@media (max-width: 1080px) {
  .project-grid {
    grid-template-columns: 1fr;
  }
}
</style>
