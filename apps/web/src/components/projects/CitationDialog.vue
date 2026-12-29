<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { english as en } from '@/locale'
import type { Snapshot } from '@/projects/research-links'
import { loadDirectoryCatalog } from '@/data/serving-client'
import { topicName } from '@/content/metric-labels'
import { labelDimensionValue } from '@/taxonomy/labels'
import { label } from '@/english/catalog'

const props = defineProps<{ item: Snapshot }>()
defineEmits<{ close: [] }>()
const dialog = ref<HTMLDialogElement>()
const image = ref('')
const text = ref('')
const field = ref<HTMLTextAreaElement>()
const status = ref('')
const t = (zh: string, english: string) => en ? english : zh
const item = props.item
const title = en ? label(item.dimension) : topicName(item.dimension)
const category = item.dimension === 'ai_role' && item.category === 'none' ? t('产品功能未使用 AI', 'No AI features') :
  en ? label(item.category) : labelDimensionValue(item.dimension, item.category)
const source = 'https://cidinsight.cn/' + (en ? 'en/' : '') + 'analytics/research/chart-datasets/' + item.id
const number = item.count.toLocaleString('en-US') + t(' 个项目 / ', ' projects / ') +
  item.denominator.toLocaleString('en-US') + t(' 个已分析项目', ' analyzed projects') + ' (' + (item.share * 100).toFixed(1) + '%)'
const multi = !['primary_domain', 'primary_jtbd', 'ai_role', 'open_source', 'monetization_status'].includes(item.dimension)
const zoom = ref(false)

async function copy() {
  try {
    await navigator.clipboard.writeText(text.value)
    status.value = t('已复制', 'Copied')
  } catch {
    field.value?.focus()
    field.value?.select()
    status.value = t('请手动复制已选文字。', 'Copy the selected text manually.')
  }
}

onMounted(async () => {
  dialog.value?.showModal()
  try {
    const { meta } = await loadDirectoryCatalog()
    const date = meta.source_snapshot_generated_at?.slice(0, 10)
    if (!date || !/^\d{4}-\d{2}-\d{2}$/.test(date) || item.denominator !== meta.analyzed_sample_size) throw new Error()
    const scope = t('截至 ' + date + ' · 名录样本。' + (multi ? '标签可重叠。' : '') + '不能据此估算市场份额。',
      'As of ' + date + ' · Directory sample. ' + (multi ? 'Tags may overlap. ' : '') + 'This is not market share.')
    const note = t('链接打开当前数据，数值可能更新。', 'The link opens current data. Figures may change.')
    text.value = [title + ' · ' + category, number, scope, 'CID Insights · ' + source, note].join('\n')
    const canvas = document.createElement('canvas')
    canvas.width = 1400
    const ctx = canvas.getContext('2d')!
    const rows: { text: string; top: number; font: string; color: string }[] = []
    let y = 72
    function line(value: string, size: number, color = '#142b44') {
      const font = (size > 35 ? 'bold ' : '') + size + 'px sans-serif'
      ctx.font = font
      let part = ''
      for (const char of value) {
        if (ctx.measureText(part + char).width > 1250) {
          rows.push({ text: part, top: y, font, color })
          y += size * 1.45
          part = ''
        }
        part += char
      }
      rows.push({ text: part, top: y, font, color })
      y += size * 1.45 + 14
    }
    line('CID Insights   /   ' + title, 32, '#285bb0')
    line(category, 60)
    line(number, 52)
    const bar = y
    y += 80
    line(scope, 30)
    line(source, 26, '#425a72')
    line(note, 24, '#425a72')
    canvas.height = Math.ceil(y + 40)
    ctx.fillStyle = '#f6f9ff'
    ctx.fillRect(0, 0, canvas.width, canvas.height)
    ctx.fillStyle = '#dbe5f4'
    ctx.fillRect(72, bar, 1250, 32)
    ctx.fillStyle = '#245fc1'
    ctx.fillRect(72, bar, 1250 * item.share, 32)
    ctx.textBaseline = 'top'
    for (const row of rows) {
      ctx.font = row.font
      ctx.fillStyle = row.color
      ctx.fillText(row.text, 72, row.top)
    }
    image.value = canvas.toDataURL('image/png')
  } catch { status.value = t('无法核对本次数据，暂不提供导出。', 'This figure could not be verified.') }
})
</script>

<template>
  <Teleport to="body">
    <dialog ref="dialog" aria-labelledby="citation-title" @close="$emit('close')">
      <button class="close" @click="dialog?.close()">{{ t('关闭', 'Close') }}</button>
      <h2 id="citation-title">{{ t('引用这项数据', 'Cite this figure') }}</h2>
      <template v-if="image">
        <div class="preview"><button :aria-pressed="zoom" :aria-label="t('放大预览', 'Zoom preview')" :class="{ zoom }" @click="zoom = !zoom"><img :src="image" :alt="text"></button></div>
        <textarea ref="field" readonly :value="text" :aria-label="t('引用原文', 'Citation text')" />
        <button @click="copy">{{ t('复制文字与出处', 'Copy with source') }}</button>
        <a :href="image" :download="'cid-' + item.dimension + '-' + item.category + '.png'">{{ t('保存 PNG', 'Save PNG') }}</a>
      </template>
      <p role="status">{{ status }}</p>
    </dialog>
  </Teleport>
</template>

<style scoped>
dialog { width: min(94vw, 720px); max-height: 90dvh; margin: auto; border-radius: var(--radius-md); padding: 18px; color: var(--ink); background: var(--surface); border: 1px solid var(--line); }
dialog::backdrop { background: #111c3366; }
img, textarea { display: block; width: 100%; margin: 12px 0; }
textarea { min-height: 9em; color: var(--ink); background: var(--surface-muted); border: 1px solid var(--line); padding: 8px; }
a, button { background: transparent; color: var(--blue); cursor: pointer; font-weight: 650; padding: 8px; display: inline-block; }
.close { float: right; }
.preview { overflow: auto; }
.preview button { width: 100%; padding: 0; cursor: zoom-in; }
.preview button.zoom { width: 1000px; cursor: zoom-out; }
textarea { font-size: 16px; line-height: 1.5; min-height: 12em; }
</style>
