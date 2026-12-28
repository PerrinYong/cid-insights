<script setup lang="ts">
import { english, switchUrl } from '@/locale'
import { isLight, switchTheme } from '@/theme'
import { computed } from 'vue'
import { useRoute } from 'vue-router'

const route = useRoute()
const primaryNavigationItems = [
  { id: 'overview', label: english ? 'Home' : '总览', to: '/' },
  { id: 'projects', label: english ? 'Projects' : '项目库', to: '/projects' },
  { id: 'analytics', label: english ? 'Data & trends' : '数据与趋势', to: '/analytics' },
  { id: 'reports', label: english ? 'Reports' : '分析报告', to: '/reports' },
]
const currentSection = computed(() => route.meta.navSection)
</script>

<template>
  <header class="top-nav">
    <div class="top-nav__inner">
      <RouterLink class="brand" to="/" :aria-label="english ? 'CID Insights home' : '中国独立开发者洞察首页'">
        <svg class="brand__mark" viewBox="0 0 32 32" aria-hidden="true">
          <path fill="currentColor" d="M2 9 16 1l14 8-6.5 3.7L16 8.4 8.5 12.7V21L2 17.3z"/>
          <path fill="currentColor" d="M2 20.7 16 29l14-8.3v-7.5L16 21.4 2 13.2z"/>
          <path fill="currentColor" opacity=".65" d="m10.4 15.1 5.6-3.3 5.6 3.3-5.6 3.3z"/>
        </svg>
        <span class="brand__name">{{ english ? 'CID Insights' : '中国独立开发者洞察' }}</span>
      </RouterLink>

      <nav class="nav-links" :aria-label="english ? 'Main navigation' : '主要导航'">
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
        <RouterLink class="about-link" to="/about">{{ english ? 'About' : '关于' }}</RouterLink>
        <a v-if="!route.path.startsWith('/admin/')" class="language" :href="switchUrl(route.fullPath)"
          :lang="english ? 'zh-CN' : 'en'" :hreflang="english ? 'zh-CN' : 'en'"
          :aria-label="english ? '切换到中文' : 'Switch to English'">{{ english ? '中文' : 'EN' }}</a>
        <button class="icon-button" type="button" :aria-label="english ? (isLight ? 'Switch to dark mode' : 'Switch to light mode') : isLight ? '切换到深色模式' : '切换到浅色模式'" :title="english ? (isLight ? 'Dark mode' : 'Light mode') : isLight ? '深色模式' : '浅色模式'" @click="switchTheme">
          <svg v-if="isLight" viewBox="0 0 24 24" aria-hidden="true"><path d="M20.5 14.5A9 9 0 0 1 9.5 3.5a9 9 0 1 0 11 11Z"/></svg>
          <svg v-else viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5"/></svg>
        </button>
        <RouterLink class="icon-button" to="/projects" :aria-label="english ? 'Search projects' : '搜索项目'">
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
  background: var(--surface);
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
  width: fit-content;
  gap: 10px;
  align-items: center;
}

.brand__mark { width: 32px; height: 32px; color: var(--accent); flex-shrink: 0; }
.icon-button:hover { color: var(--blue); background: var(--surface-muted); }

.brand__name {
  overflow: hidden;
  font-size: 17px;
  font-weight: 700;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.nav-links {
  display: flex;
  height: 64px;
  gap: clamp(24px, 3vw, 44px);
  align-items: stretch;
}

.nav-links a {
  position: relative;
  display: inline-flex;
  align-items: center;
  color: var(--ink-soft);
  font-size: 14px;
  font-weight: 500;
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
  color: var(--blue);
}

.nav-links a.nav-link--active::after {
  background: var(--accent);
}

.nav-actions {
  display: flex;
  color: var(--ink-soft);
  gap: 4px;
  align-items: center;
  justify-content: flex-end;
}

.about-link,
.language {
  display: grid;
  place-items: center;
  min-width: 38px;
  min-height: 42px;
  font-size: 13px;
  font-weight: 600;
}
.about-link { padding-inline: 5px; white-space: nowrap; }
.about-link:hover, .about-link.router-link-active, .language:hover { color: var(--blue); }

.icon-button {
  display: inline-flex;
  width: 44px;
  height: 44px;
  align-items: center;
  justify-content: center;
  border-radius: var(--radius-sm);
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

@media (max-width: 920px) {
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
  .top-nav__inner { width: calc(100% - 16px); grid-template-columns: auto minmax(0, 1fr) auto; gap: 6px; }
  .brand__mark { width: 27px; }
  .nav-actions a.icon-button { display: none; }
  .nav-actions { gap: 0; }
  .icon-button { width: 36px; }
  .nav-links { gap: 0; justify-content: space-evenly; }
  .nav-links a { flex-shrink: 0; font-size: clamp(12px, 3.25vw, 14px); padding: 0 3px; }
}
@media (max-width: 470px) {
  .top-nav__inner { grid-template-columns: 1fr auto; gap: 0; }
  .brand__name { display: block; font-size: 14px; }
  .nav-links { grid-area: 2 / 1 / 3 / -1; height: 38px; justify-content: space-around; }
  .nav-links a { font-size: 14px; }
}
</style>
