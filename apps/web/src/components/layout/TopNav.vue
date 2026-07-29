<script setup lang="ts">
const primaryNavigationItems = [
  { label: '概览', to: '/' },
  { label: '发现', to: '/discover' },
  { label: '项目', to: '/projects' },
  { label: '趋势', to: '/trends' },
  { label: '图谱', to: '/landscape' },
  { label: '洞察', to: '/reports' },
]
</script>

<template>
  <header class="top-nav">
    <div class="top-nav__inner">
      <RouterLink class="brand" to="/" aria-label="CID Insights 首页">
        <span class="brand__mark">CID</span>
        <span class="brand__name">Independent Developer Insights</span>
      </RouterLink>

      <nav class="nav-links" aria-label="主要导航">
        <RouterLink
          v-for="navigationItem in primaryNavigationItems"
          :key="navigationItem.to"
          :to="navigationItem.to"
        >
          {{ navigationItem.label }}
        </RouterLink>
      </nav>

      <div class="nav-actions">
        <button class="icon-button" type="button" aria-label="搜索项目">⌕</button>
        <RouterLink class="method-link" to="/methodology">方法</RouterLink>
      </div>
    </div>
  </header>
</template>

<style scoped>
.top-nav {
  position: sticky;
  z-index: 20;
  top: 0;
  border-bottom: 1px solid rgb(187 185 176 / 0.7);
  background: rgb(243 241 235 / 0.88);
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
  background: var(--ink);
  font-family: var(--font-mono);
  font-size: 11px;
  font-weight: 800;
  letter-spacing: 0.08em;
}

.brand__name {
  overflow: hidden;
  font-size: 13px;
  font-weight: 700;
  text-overflow: ellipsis;
  white-space: nowrap;
}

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
.nav-links a.router-link-active {
  color: var(--ink);
}

.nav-links a.router-link-active::after {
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
  width: 34px;
  height: 34px;
  align-items: center;
  justify-content: center;
  border: 1px solid var(--line);
  border-radius: 50%;
  background: transparent;
  cursor: pointer;
  font-size: 22px;
}

.method-link {
  color: var(--ink-soft);
  font-size: 13px;
  font-weight: 650;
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

  .method-link {
    display: none;
  }
}

@media (max-width: 640px) {
  .top-nav__inner {
    width: min(calc(100% - 24px), var(--page-width));
    grid-template-columns: auto minmax(0, 1fr);
  }

  .nav-links {
    justify-content: flex-start;
  }

  .nav-actions {
    display: none;
  }
}
</style>
