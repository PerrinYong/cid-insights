<script setup lang="ts">
import { formatGeneratedAt, type ServingMeta } from '@/data/serving'

defineProps<{
  meta: ServingMeta
}>()
</script>

<template>
  <aside class="data-scope" aria-label="当前数据范围与限制">
    <div class="data-scope__summary">
      <span>
        共收录
        <strong>{{ meta.sample_size.toLocaleString('zh-CN') }}</strong>
        个
      </span>
      <span aria-hidden="true">·</span>
      <span>
        已分析
        <strong>{{ meta.analyzed_sample_size.toLocaleString('zh-CN') }}</strong>
        个
      </span>
    </div>
    <details class="data-scope__details">
      <summary>更新时间与统计范围</summary>
      <p>名录更新于 {{ meta.source_snapshot_generated_at ? formatGeneratedAt(meta.source_snapshot_generated_at) : '时间未记录' }}，分析结果生成于 {{ formatGeneratedAt(meta.generated_at) }}。</p>
      <ul>
        <li v-for="limitation in meta.limitations" :key="limitation">
          {{ limitation }}
        </li>
      </ul>
      <p class="data-scope__version">统计范围仅限当前名录收录的项目。</p>
    </details>
  </aside>
</template>
