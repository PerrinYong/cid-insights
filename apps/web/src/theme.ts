import { computed, ref } from 'vue'

export const isLight = ref(typeof document === 'undefined' || document.documentElement.dataset.theme !== 'dark')

export function switchTheme() {
  isLight.value = !isLight.value
  const theme = isLight.value ? 'light' : 'dark'
  document.documentElement.dataset.theme = theme
  document.querySelector('meta[name="theme-color"]')?.setAttribute('content', isLight.value ? '#f5f7fb' : '#101827')
  try {
    localStorage.setItem('cid-theme', theme)
  } catch { /* Keep this tab usable without persistent storage. */ }
}

// Canvas renderers need resolved colours, including when a mounted chart changes theme.
export const chartTheme = computed(() => {
  const palette = isLight.value
    ? ['#2966d8', '#985c2c', '#34786d', '#865679', '#915052', '#597596', '#6e7139', '#875c43']
    : ['#79acff', '#d7b785', '#89c6b7', '#b5a4d3', '#d79695', '#91a1bf', '#b5bd88', '#b89d92']
  const text = isLight.value ? '#40516a' : '#bec9d3'
  const grid = isLight.value ? '#dce3ee' : '#334560'
  return {
    palette, text, grid,
    axis: {
      axisLine: { lineStyle: { color: grid } },
      axisTick: { show: false },
      axisLabel: { color: text, fontSize: 12 },
      nameTextStyle: { color: text },
      splitLine: { lineStyle: { color: grid } },
    },
    tooltip: {
      backgroundColor: isLight.value ? '#ffffff' : '#202d42',
      borderColor: grid,
      textStyle: { color: text },
      confine: true,
    },
  }
})
