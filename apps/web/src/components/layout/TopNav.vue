<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'

const route = useRoute()
const primaryNavigationItems = [
  { id: 'overview', label: '总览', to: '/' },
  { id: 'projects', label: '项目库', to: '/projects' },
  { id: 'analytics', label: '数据与趋势', to: '/analytics' },
  { id: 'reports', label: '分析报告', to: '/reports' },
]
const currentSection = computed(() => route.meta.navSection)
</script>

<template>
  <header class="top-nav">
    <div class="top-nav__inner">
      <RouterLink class="brand" to="/" aria-label="CID Insights 首页">
        <span class="brand__mark">CID</span>
        <span class="brand__name">CID Insights<small>中国独立开发者洞察</small></span>
      </RouterLink>

      <nav class="nav-links" aria-label="主要导航">
        <RouterLink
          v-for="navigationItem in primaryNavigationItems"
          :key="navigationItem.to"
          :to="navigationItem.to"
          :class="{ 'nav-link--active': currentSection === navigationItem.id }"
          :aria-current="currentSection === navigationItem.id ? 'page' : undefined"
        >
          {{ navigationItem.label }}
        </RouterLink>
      </nav>

      <div class="nav-actions">
        <RouterLink class="icon-button" to="/projects" aria-label="搜索项目">
          <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="6.5"/><path d="m16 16 4 4"/></svg>
        </RouterLink>
      </div>
    </div>
  </header>
</template>

<style scoped>
.top-nav {
  position: sticky;
  z-index: 20;
  top: 0;
  border-bottom: 1px solid var(--line);
  background: rgb(255 255 255 / 0.96);
  backdrop-filter: blur(16px);
}

.top-nav__inner {
  display: grid;
  width: min(calc(100% - 40px), var(--page-width));
  min-height: 64px;
  grid-template-columns: minmax(240px, 1fr) auto minmax(150px, 1fr);
  gap: 22px;
  align-items: center;
  margin-inline: auto;
}

.brand {
  display: inline-flex;
  min-width: 0;
  gap: 11px;
  align-items: center;
}

.brand__mark {
  display: inline-flex;
  width: 38px;
  height: 28px;
  align-items: center;
  justify-content: center;
  border-radius: 7px;
  color: #fff;
  background: var(--blue);
  font-family: var(--font-mono);
  font-size: 11px;
  font-weight: 800;
  letter-spacing: 0.08em;
}

.brand__name {
  overflow: hidden;
  font-size: 16px;
  font-weight: 700;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.brand__name small { display: block; color: var(--ink-faint); font-size: 11px; font-weight: 400; letter-spacing: 0.06em; }

.nav-links {
  display: flex;
  height: 64px;
  gap: 28px;
  align-items: stretch;
}

.nav-links a {
  position: relative;
  display: inline-flex;
  align-items: center;
  color: var(--ink-soft);
  font-size: 14px;
  font-weight: 600;
}

.nav-links a::after {
  position: absolute;
  right: 0;
  bottom: -1px;
  left: 0;
  height: 2px;
  background: transparent;
  content: '';
}

.nav-links a:hover,
.nav-links a.nav-link--active {
  color: var(--ink);
}

.nav-links a.nav-link--active::after {
  background: var(--blue);
}

.nav-actions {
  display: flex;
  gap: 12px;
  align-items: center;
  justify-content: flex-end;
}

.icon-button {
  display: inline-flex;
  width: 44px;
  height: 44px;
  align-items: center;
  justify-content: center;
  border: 1px solid var(--line);
  border-radius: 50%;
  background: transparent;
  cursor: pointer;
}

.icon-button svg {
  width: 18px;
  height: 18px;
  fill: none;
  stroke: currentcolor;
  stroke-linecap: round;
  stroke-width: 1.8;
}

@media (max-width: 860px) {
  .top-nav__inner {
    grid-template-columns: auto 1fr auto;
  }

  .brand__name {
    display: none;
  }

  .nav-links {
    overflow-x: auto;
    gap: 20px;
    scrollbar-width: none;
  }

}

@media (max-width: 640px) {
  .top-nav__inner {
    width: min(calc(100% - 24px), var(--page-width));
    grid-template-columns: auto minmax(0, 1fr);
    gap: 14px;
  }

  .nav-links {
    justify-content: flex-start;
    gap: 16px;
  }

  .nav-links a { flex-shrink: 0; }

  .nav-actions {
    display: none;
  }
}
</style>
