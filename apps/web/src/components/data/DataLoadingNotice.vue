<script setup lang="ts">
defineProps<{
  message: string
}>()
</script>

<template>
  <div
    class="data-notice"
    role="status"
    aria-live="polite"
    aria-busy="true"
    data-testid="data-loading"
  >
    {{ message }}
  </div>
</template>
