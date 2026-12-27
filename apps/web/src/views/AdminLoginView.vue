<script setup lang="ts">
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { setAdminToken } from '@/data/admin-auth'
import { verifyAdminToken } from '@/data/serving'

const route = useRoute()
const router = useRouter()
const token = ref('')
const error = ref('')
const loading = ref(false)

async function login(): Promise<void> {
  error.value = ''
  loading.value = true
  try {
    await verifyAdminToken(token.value.trim())
    setAdminToken(token.value.trim())
    const redirect = typeof route.query.redirect === 'string' && route.query.redirect.startsWith('/admin/')
      ? route.query.redirect
      : '/admin/data-methodology'
    await router.replace(redirect)
  } catch (reason) {
    error.value = reason instanceof Error ? reason.message : '管理员身份验证失败。'
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="admin-login">
    <form class="admin-login__card panel" @submit.prevent="login">
      <p class="eyebrow">Administrator</p>
      <h1>管理员访问</h1>
      <p>数据质量、分析方法和运行版本不属于公众报告内容。请输入独立管理员令牌继续；令牌只保存在当前浏览器会话中。</p>
      <label><span>管理员令牌</span><input v-model="token" type="password" autocomplete="current-password" minlength="32" required /></label>
      <p v-if="error" class="admin-login__error" role="alert">{{ error }}</p>
      <button class="button button--primary" type="submit" :disabled="loading">{{ loading ? '正在验证…' : '进入管理员区域' }}</button>
      <RouterLink class="text-link" to="/">返回公众网站</RouterLink>
    </form>
  </div>
</template>

<style scoped>
.admin-login { display: grid; min-height: calc(100vh - 210px); place-items: center; padding-block: 48px; }
.admin-login__card { display: grid; width: min(100%, 560px); gap: 18px; padding: clamp(26px, 5vw, 48px); }
.admin-login h1 { margin: 0; font-size: 38px; }
.admin-login p { margin: 0; color: var(--ink-soft); }
.admin-login label { display: grid; gap: 7px; font-size: 13px; font-weight: 700; }
.admin-login input { min-height: 44px; padding: 8px 11px; border: 1px solid var(--line-strong); border-radius: var(--radius-sm); background: var(--surface); }
.admin-login__error { color: var(--orange) !important; }
.admin-login .text-link { width: fit-content; font-size: 13px; }
</style>
