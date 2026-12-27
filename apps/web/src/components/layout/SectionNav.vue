<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'

const props = defineProps<{ section: 'analytics' | 'reports'; showTopic?: boolean; reportType?: string }>()
const route = useRoute()
const navigation = ref<HTMLElement>()

function revealCurrentItem() {
  const nav = navigation.value
  const item = nav?.querySelector<HTMLElement>('.section-nav__active')
  if (!nav || !item || !nav.clientWidth) return
  const left = item.offsetLeft - nav.scrollLeft
  if (left < 0 || left + item.offsetWidth > nav.clientWidth) {
    nav.scrollLeft = item.offsetLeft - (nav.clientWidth - item.offsetWidth) / 2
  }
}

// The first-response summary can hide this nav until the page data arrives.
// Observe its own width so revealing the page or rotating the phone restores the active tab.
let observer: ResizeObserver | undefined
onMounted(() => {
  revealCurrentItem()
  if (!navigation.value || !('ResizeObserver' in window)) return
  observer = new ResizeObserver(revealCurrentItem)
  observer.observe(navigation.value)
})
onBeforeUnmount(() => observer?.disconnect())
watch([() => route.fullPath, () => props.reportType, () => props.showTopic], revealCurrentItem, { flush: 'post' })

const items = computed(() =>
  props.section === 'analytics'
    ? [
        { label: '数据总览', to: '/analytics' },
        { label: '总体统计', to: '/analytics/overview' },
        { label: '月度观察', to: '/analytics/monthly' },
        { label: '趋势分析', to: '/analytics/trends' },
        { label: '关系图谱', to: '/analytics/relationships' },
        { label: '图表目录', to: '/analytics/research/charts' },
        { label: '指标说明', to: '/analytics/research/metric-definitions' },
      ]
    : [
        { label: '全部报告', to: '/reports' },
        { label: '月度报告', to: '/reports?type=monthly' },
        { label: '长期趋势', to: '/reports?type=trend' },
        ...(props.showTopic ? [{ label: '专题研究', to: '/reports?type=topic' }] : []),
      ],
)

function isCurrent(to: string): boolean {
  const [path, query] = to.split('?')
  if (props.section === 'reports' && props.reportType) {
    const selected = ['monthly', 'trend', 'topic'].includes(props.reportType) ? props.reportType : null
    return new URLSearchParams(query).get('type') === selected
  }
  if (props.section === 'analytics' && path !== '/analytics') {
    if (route.path !== path && !route.path.startsWith(`${path}/`)) return false
  } else if (props.section === 'reports' && !query) {
    if (route.path !== path && !route.path.startsWith(`${path}/`)) return false
  } else if (route.path !== path) return false
  if (!query) return props.section === 'analytics' || !route.query.type
  return new URLSearchParams(query).get('type') === route.query.type
}
</script>

<template>
  <nav ref="navigation" class="section-nav" :aria-label="section === 'analytics' ? '数据与趋势导航' : '分析报告导航'">
    <RouterLink
      v-for="item in items"
      :key="item.to"
      :to="item.to"
      :aria-current="isCurrent(item.to) ? 'page' : undefined"
      :class="{ 'section-nav__active': isCurrent(item.to) }"
    >
      {{ item.label }}
    </RouterLink>
  </nav>
</template>

<style scoped>
.section-nav { position: sticky; z-index: 10; top: 64px; display: flex; overflow-x: auto; gap: 6px; padding: 6px; border-bottom: 1px solid var(--line); background: var(--canvas); box-shadow: var(--shadow-soft); scrollbar-width: none; }
.section-nav a { display: inline-flex; align-items: center; min-height: 44px; flex: 0 0 auto; padding: 7px 13px; border-radius: var(--radius-sm); color: var(--ink-soft); font-size: 14px; font-weight: 650; }
.section-nav a:hover, .section-nav__active { color: var(--blue) !important; background: var(--blue-soft); }
@media (max-width: 640px) { .section-nav { top: 64px; margin-inline: -6px; border-radius: var(--radius-sm); } }
</style>
