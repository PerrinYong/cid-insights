<script setup lang="ts">
import { ref } from 'vue'

defineProps<{
  denominatorDescription: string
  timeBasis: string
  limitations: string[]
}>()

const open = ref(false)
</script>

<template>
  <div class="methodology">
    <button type="button" :aria-expanded="open" @click="open = !open">
      {{ open ? '收起口径' : '口径与限制' }}
    </button>
    <div v-if="open" class="methodology__body">
      <dl>
        <div>
          <dt>样本范围（分母）</dt>
          <dd>{{ denominatorDescription }}</dd>
        </div>
        <div>
          <dt>时间</dt>
          <dd>{{ timeBasis }}</dd>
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
  min-height: 44px;
  font-size: 14px;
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
