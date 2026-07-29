<script setup lang="ts">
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
      aria-label="重新加载数据"
      @click="$emit('retry')"
    >
      重试
    </button>
  </div>
</template>
