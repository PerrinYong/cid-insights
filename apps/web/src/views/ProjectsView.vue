<script setup lang="ts">
import StatusPill from '@/components/data/StatusPill.vue'
import { frameworkDemoMetadata, projectSummaries } from '@/data/framework-demo'
</script>

<template>
  <div class="page">
    <header class="page-header">
      <div>
        <p class="eyebrow">Projects</p>
        <h1 class="page-title">用问题、用户与产品机制查找项目。</h1>
        <p class="page-lede">
          项目浏览不再只是名称列表；每一行都连接项目事实、Agent 分析、证据和相关趋势。
        </p>
      </div>
    </header>

    <div class="demo-notice">{{ frameworkDemoMetadata.notice }}</div>

    <section class="explorer panel">
      <div class="explorer__toolbar">
        <label class="search">
          <span>⌕</span>
          <input type="search" placeholder="搜索项目、问题、用户或技术…" />
        </label>
        <button class="button" type="button">领域</button>
        <button class="button" type="button">用户任务</button>
        <button class="button" type="button">产品形态</button>
        <button class="button" type="button">AI 角色</button>
        <button class="button" type="button">更多筛选</button>
      </div>

      <div class="explorer__summary">
        <span>显示 <strong>1,248</strong> 个规范项目</span>
        <span>已应用 0 个筛选</span>
        <button type="button">按收录时间排序⌄</button>
      </div>

      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>项目与说明</th>
              <th>用户任务</th>
              <th>产品形态</th>
              <th>AI 角色</th>
              <th>状态</th>
              <th>分析状态</th>
              <th>收录时间</th>
            </tr>
          </thead>
          <tbody>
          <tr v-for="project in projectSummaries" :key="project.id">
              <td>
                <RouterLink :to="`/projects/${project.id}`">
                  <strong>{{ project.name }}</strong>
                  <span>{{ project.summary }}</span>
                </RouterLink>
              </td>
              <td>{{ project.takeaways[0] }}</td>
              <td><span class="chip">{{ project.form }}</span></td>
              <td>{{ project.aiRole }}</td>
              <td>{{ project.status }}</td>
              <td><StatusPill :state="project.analysisState" /></td>
              <td class="mono">{{ project.collectedOn }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>
  </div>
</template>

<style scoped>
.explorer {
  overflow: hidden;
}

.explorer__toolbar {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  padding: 16px;
  border-bottom: 1px solid var(--line);
}

.search {
  display: flex;
  min-width: min(380px, 100%);
  min-height: 40px;
  gap: 8px;
  align-items: center;
  padding: 0 13px;
  border: 1px solid var(--line-strong);
  border-radius: 999px;
  background: var(--surface-strong);
}

.search input {
  width: 100%;
  border: 0;
  outline: 0;
  background: transparent;
}

.explorer__summary {
  display: flex;
  gap: 18px;
  align-items: center;
  padding: 10px 18px;
  color: var(--ink-faint);
  background: var(--surface-muted);
  font-size: 12px;
}

.explorer__summary button {
  margin-left: auto;
  color: var(--ink-soft);
  background: transparent;
}

.table-wrap {
  overflow-x: auto;
}

table {
  width: 100%;
  min-width: 1100px;
  border-collapse: collapse;
}

th,
td {
  padding: 16px 18px;
  border-bottom: 1px solid var(--line);
  text-align: left;
  vertical-align: top;
}

th {
  color: var(--ink-faint);
  font-size: 11px;
  font-weight: 650;
  letter-spacing: 0.03em;
}

td {
  color: var(--ink-soft);
  font-size: 13px;
}

td:first-child {
  width: 34%;
}

td:first-child strong,
td:first-child span {
  display: block;
}

td:first-child strong {
  margin-bottom: 5px;
  color: var(--ink);
  font-size: 15px;
}

td:first-child span {
  display: -webkit-box;
  overflow: hidden;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
}

tbody tr:hover {
  background: #fff;
}

.mono {
  font-family: var(--font-mono);
  font-size: 11px;
}
</style>
