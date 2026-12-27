<script setup lang="ts">
import { missing } from '@/seo/pages'
</script>

<template>
  <div class="page">
    <h1 class="page-title">{{ missing.heading }}</h1>
    <p>{{ missing.description }}</p>
    <p><RouterLink to="/projects">查看项目库</RouterLink> · <RouterLink to="/reports">阅读分析报告</RouterLink></p>
  </div>
</template>
