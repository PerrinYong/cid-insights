<script setup lang="ts">
import { ref } from 'vue'

defineProps<{
  analyticsRunId: string
  metricIds: string[]
  methodology: string
  denominatorDescription: string
  timeBasis: string
  taxonomyVersions: string[]
  limitations: string[]
}>()

const open = ref(false)
</script>

<template>
  <div class="methodology">
    <button type="button" :aria-expanded="open" @click="open = !open">
      {{ open ? '收起方法' : '方法与溯源' }}
    </button>
    <div v-if="open" class="methodology__body">
      <dl>
        <div>
          <dt>Analytics Run</dt>
          <dd>{{ analyticsRunId }}</dd>
        </div>
        <div>
          <dt>Metric</dt>
          <dd>{{ metricIds.join('、') || '矩阵统计' }}</dd>
        </div>
        <div>
          <dt>方法</dt>
          <dd>{{ methodology }}</dd>
        </div>
        <div>
          <dt>分母</dt>
          <dd>{{ denominatorDescription }}</dd>
        </div>
        <div>
          <dt>时间</dt>
          <dd>{{ timeBasis }}</dd>
        </div>
        <div>
          <dt>Taxonomy</dt>
          <dd>{{ taxonomyVersions.join('、') }}</dd>
        </div>
      </dl>
      <ul>
        <li v-for="item in limitations" :key="item">{{ item }}</li>
      </ul>
    </div>
  </div>
</template>

<style scoped>
.methodology button {
  padding: 0;
  color: var(--blue);
  background: transparent;
  cursor: pointer;
  font-size: 11px;
  font-weight: 700;
}

.methodology__body {
  display: grid;
  gap: 12px;
  padding-top: 14px;
}

.methodology dl,
.methodology ul { margin: 0; }
.methodology dl { display: grid; gap: 8px; }
.methodology dl > div { display: grid; grid-template-columns: 110px 1fr; gap: 10px; }
.methodology dt { color: var(--ink-faint); font-family: var(--font-mono); }
.methodology dd { margin: 0; overflow-wrap: anywhere; }
.methodology ul { padding-left: 18px; }
</style>
