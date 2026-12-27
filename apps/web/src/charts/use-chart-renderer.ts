import { onBeforeUnmount, onMounted, ref, shallowRef } from 'vue'
import type VChart from 'vue-echarts'

// Keep the plot's space and its data table available while the drawing code is deferred.
export function useChartRenderer(rootMargin = '0px') {
  const plot = ref<HTMLElement>()
  const renderer = shallowRef<typeof VChart>()
  const failed = ref(false)
  let observer: IntersectionObserver | undefined

  async function loadPlot() {
    observer?.disconnect()
    try {
      const chart = await import('@/charts/renderer')
      renderer.value = chart.default
    } catch {
      failed.value = true
    }
  }

  onMounted(() => {
    if (!('IntersectionObserver' in window)) return void loadPlot()
    observer = new IntersectionObserver(entries => {
      if (entries.some(entry => entry.isIntersecting)) void loadPlot()
    }, { rootMargin })
    if (plot.value) observer.observe(plot.value)
  })
  onBeforeUnmount(() => observer?.disconnect())

  // Browsers may cache a rejected module import for the lifetime of this document.
  function reloadPage() {
    window.location.reload()
  }

  return { plot, renderer, failed, reloadPage }
}
