<script setup lang="ts">
import { computed } from 'vue'

import { formatGeneratedAt, type ServingMeta } from '@/data/serving'

const props = defineProps<{
  meta: ServingMeta
}>()

const analysisCoverage = computed(() => {
  if (!props.meta.sample_size) return '0%'
  return new Intl.NumberFormat('zh-CN', {
    style: 'percent',
    maximumFractionDigits: 1,
  }).format(props.meta.analyzed_sample_size / props.meta.sample_size)
})
</script>

<template>
  <aside class="data-scope" aria-label="当前数据范围与限制">
    <div class="data-scope__summary">
      <span>
        项目目录
        <strong>{{ meta.sample_size.toLocaleString('zh-CN') }}</strong>
        个
      </span>
      <span aria-hidden="true">·</span>
      <span>
        已审核语义样本
        <strong>{{ meta.analyzed_sample_size.toLocaleString('zh-CN') }}</strong>
        个（{{ analysisCoverage }}）
      </span>
      <span aria-hidden="true">·</span>
      <span>
        来源快照
        {{
          meta.source_snapshot_generated_at
            ? formatGeneratedAt(meta.source_snapshot_generated_at)
            : '时间未记录'
        }}
      </span>
      <span aria-hidden="true">·</span>
      <span>结果生成 {{ formatGeneratedAt(meta.generated_at) }}</span>
    </div>
    <details class="data-scope__details">
      <summary>查看口径与限制</summary>
      <ul>
        <li v-for="limitation in meta.limitations" :key="limitation">
          {{ limitation }}
        </li>
      </ul>
      <p class="data-scope__version">
        数据版本 {{ meta.data_version }} · 上游 revision {{ meta.source_revision.slice(0, 8) }}
      </p>
      <RouterLink to="/methodology">查看完整方法与数据健康 →</RouterLink>
    </details>
  </aside>
</template>
