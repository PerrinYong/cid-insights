<script setup lang="ts">
import { english } from '@/locale'

defineProps<{
  message: string
}>()

defineEmits<{
  retry: []
}>()
</script>

<template>
  <div class="data-notice data-notice--error" role="alert">
    <span class="data-notice__message">{{ message }}</span>
    <button
      class="data-notice__action"
      type="button"
      :aria-label="english ? 'Reload data' : '重新加载数据'"
      @click="$emit('retry')"
    >
      {{ english ? 'Retry' : '重试' }}
    </button>
  </div>
</template>
