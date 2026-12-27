<script setup lang="ts">
import { computed } from 'vue'
import type { Distribution } from '@/data/serving'
import { labelDimensionValue } from '@/taxonomy/labels'

const props = defineProps<{ distributions: Distribution[] }>()
const topics = [
  { dimension: 'primary_domain', filter: 'domain', question: '项目集中在哪些领域？' },
  { dimension: 'ai_role', filter: 'ai', question: 'AI 在产品中起什么作用？' },
  { dimension: 'status', filter: 'status', question: '有多少项目已经上线？' },
]
const groups = computed(() => topics.flatMap(topic => {
  const group = props.distributions.find(item => item.dimension === topic.dimension)
  return group?.items.length ? [{ ...topic, ...group }] : []
}))
const percent = new Intl.NumberFormat('zh-CN', { style: 'percent', maximumFractionDigits: 1 })
</script>

<template>
  <section>
    <header class="section-heading">
      <div><h2>项目构成</h2><p>每组最多列出五类。点选一行，查看这一类项目的具体做法。</p></div>
      <RouterLink class="text-link" to="/analytics/overview">完整统计与图表 →</RouterLink>
    </header>
    <div class="distribution-grid">
      <article v-for="group in groups" :key="group.dimension" class="panel">
        <h3>{{ group.question }}</h3>
        <p>共 {{ group.sample_size.toLocaleString('zh-CN') }} 个{{ group.filter === 'status' ? '收录' : '已分析' }}项目</p>
        <RouterLink v-for="entry in group.items.slice(0, 5)" :key="entry.value"
          :to="{ path: '/projects', query: { [group.filter]: entry.value, analysis: group.filter === 'status' ? undefined : 'approved' } }">
          <span>{{ labelDimensionValue(group.dimension, entry.value) }}</span>
          <i aria-hidden="true"><b :style="{ width: `${entry.share * 100}%` }"></b></i>
          <span>{{ entry.count.toLocaleString('zh-CN') }} 个</span>
          <strong>{{ percent.format(entry.share) }}</strong>
          <span aria-hidden="true">›</span>
        </RouterLink>
      </article>
    </div>
  </section>
</template>

<style scoped>
.distribution-grid { display: grid; grid-template-columns: repeat(3, minmax(0,1fr)); gap: 14px; }
h2 { font-size: 22px; }
.section-heading p, .section-heading a { font-size: 14px; }
article { padding: 18px 20px; }
h3 { margin-bottom: 4px; font-size: 17px; }
article p { margin: 0 0 10px; color: var(--ink-faint); font-size: 13px; }
article a { display: grid; grid-template-columns: minmax(82px, 1fr) 1fr 56px 48px auto; gap: 8px; align-items: center; min-height: 40px; margin-inline: -6px; padding: 3px 6px; border-radius: var(--radius-sm); font-size: 14px; font-variant-numeric: tabular-nums; }
article a:hover, article a:focus-visible { background: var(--blue-soft); color: var(--blue); }
i { height: 6px; overflow: hidden; border-radius: 2px; background: var(--surface-muted); }
b { display: block; height: 100%; background: var(--accent); }
i + span, strong { text-align: right; font-weight: 500; }
i + span { color: var(--ink-soft); font-size: 13px; }
strong + span { color: var(--blue); font-size: 18px; }
@media (max-width: 1020px) {
  .distribution-grid { grid-template-columns: 1fr; }
  article a { grid-template-columns: minmax(74px,.55fr) 1fr 52px 46px auto; gap: 6px; min-height: 44px; }
}
</style>
