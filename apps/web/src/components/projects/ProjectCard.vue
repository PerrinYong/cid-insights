<script setup lang="ts">
import StatusPill from '@/components/data/StatusPill.vue'
import type { ProjectSummary } from '@/types/presentation'

defineProps<{
  project: ProjectSummary
}>()
</script>

<template>
  <article class="project-card">
    <header>
      <div class="project-card__meta">
        <span>{{ project.domain }}</span>
        <span>{{ project.form }}</span>
        <span>{{ project.status }}</span>
      </div>
      <StatusPill :state="project.analysisState" />
    </header>
    <div>
      <h3>{{ project.name }}</h3>
      <p class="project-card__summary">{{ project.summary }}</p>
    </div>
    <div class="project-card__insight">
      <strong>为什么值得关注</strong>
      <p>{{ project.whyItMatters }}</p>
    </div>
    <div class="project-card__mechanisms">
      <span v-for="mechanism in project.mechanisms" :key="mechanism" class="chip">
        {{ mechanism }}
      </span>
    </div>
    <footer>
      <span>
        {{ project.evidenceCount }} 条事实 · {{ project.inferenceCount }} 条推断
        <template v-if="project.analysisAgent && project.analysisModel">
          · {{ project.analysisAgent }} / {{ project.analysisModel }}
        </template>
      </span>
      <RouterLink class="text-link" :to="`/projects/${project.id}`">完整分析 →</RouterLink>
    </footer>
  </article>
</template>

<style scoped>
.project-card {
  display: grid;
  min-height: 370px;
  gap: 18px;
  align-content: start;
  padding: 22px;
  border: 1px solid var(--line);
  border-radius: var(--radius-md);
  background: var(--surface);
  box-shadow: var(--shadow-soft);
  transition:
    border-color 160ms ease,
    transform 160ms ease,
    box-shadow 160ms ease;
}

.project-card:hover {
  border-color: var(--line-strong);
  box-shadow: var(--shadow-float);
  transform: translateY(-2px);
}

.project-card header,
.project-card footer {
  display: flex;
  gap: 12px;
  align-items: center;
  justify-content: space-between;
}

.project-card__meta {
  display: flex;
  gap: 7px;
  color: var(--ink-faint);
  font-family: var(--font-mono);
  font-size: 10px;
  text-transform: uppercase;
}

.project-card__meta span + span::before {
  margin-right: 7px;
  content: '·';
}

.project-card h3 {
  margin-bottom: 8px;
  font-size: 22px;
}

.project-card__summary,
.project-card__insight p {
  margin-bottom: 0;
  color: var(--ink-soft);
}

.project-card__insight {
  padding: 14px 15px;
  border-left: 2px solid var(--blue);
  background: var(--blue-soft);
}

.project-card__insight strong {
  display: block;
  margin-bottom: 5px;
  font-size: 12px;
}

.project-card__insight p {
  font-size: 13px;
}

.project-card__mechanisms {
  display: flex;
  flex-wrap: wrap;
  gap: 7px;
}

.project-card footer {
  align-self: end;
  padding-top: 14px;
  border-top: 1px solid var(--line);
  color: var(--ink-faint);
  font-size: 12px;
}
</style>
