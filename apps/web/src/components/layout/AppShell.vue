<script setup lang="ts">
import { english } from '@/locale'
import TopNav from '@/components/layout/TopNav.vue'

const icpNumber = import.meta.env.VITE_CID_ICP_NUMBER?.trim()
</script>

<template>
  <div class="app-shell">
    <a class="skip-link" href="#main-content">{{ english ? 'Skip to content' : '跳到主要内容' }}</a>
    <TopNav />
    <main id="main-content" class="main-content">
      <slot />
    </main>
    <footer class="footer">
      <div>
        <strong>CID Insights</strong>
        <span>{{ english ? 'Independent products, the people they serve and how they change.' : '看见项目，也看见项目背后的需求与趋势。' }}</span>
      </div>
      <div class="footer__links">
        <a v-if="icpNumber" href="https://beian.miit.gov.cn/" target="_blank" rel="noopener noreferrer">
          {{ icpNumber }}
        </a>
        <RouterLink to="/analytics">{{ english ? 'Data & trends' : '数据与趋势' }}</RouterLink>
        <RouterLink to="/reports">{{ english ? 'Reports' : '分析报告' }}</RouterLink>
        <a href="https://github.com/1c7/chinese-independent-developer" target="_blank" rel="noreferrer">
          {{ english ? 'Source directory' : '上游项目' }} ↗
        </a>
      </div>
    </footer>
  </div>
</template>

<style scoped>
.app-shell {
  min-height: 100vh;
}

.main-content,
.footer {
  width: min(calc(100% - 40px), var(--page-width));
  margin-inline: auto;
}

.main-content {
  padding-bottom: 72px;
}

.footer {
  display: flex;
  gap: 24px;
  align-items: center;
  justify-content: space-between;
  padding-block: 24px 42px;
  border-top: 1px solid var(--line);
  color: var(--ink-soft);
  font-size: 13px;
}

.footer strong {
  margin-right: 12px;
  color: var(--ink);
}

.footer__links {
  display: flex;
  flex-wrap: wrap;
  gap: 18px;
}

.footer a:hover {
  color: var(--blue);
}

.skip-link {
  position: fixed;
  z-index: 100;
  top: 8px;
  left: 8px;
  padding: 8px 12px;
  border-radius: 6px;
  color: var(--canvas);
  background: var(--ink);
  transform: translateY(-150%);
}

.skip-link:focus {
  transform: translateY(0);
}

@media (max-width: 640px) {
  .main-content,
  .footer {
    width: min(calc(100% - 24px), var(--page-width));
  }

  .footer {
    align-items: flex-start;
    flex-direction: column;
  }
}
</style>
