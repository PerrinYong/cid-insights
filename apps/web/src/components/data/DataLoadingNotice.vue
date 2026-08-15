<script setup lang="ts">
defineProps<{
  message: string
}>()
</script>

<template>
  <div
    class="data-skeleton"
    role="status"
    aria-live="polite"
    aria-busy="true"
    data-testid="data-loading"
  >
    <span class="sr-only">{{ message }}</span>
    <span class="data-skeleton__line data-skeleton__line--short"></span>
    <span class="data-skeleton__line"></span>
    <span class="data-skeleton__line data-skeleton__line--medium"></span>
  </div>
</template>
