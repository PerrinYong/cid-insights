<script setup lang="ts">
import { english } from '@/locale'
import { analyticsEnabled, chooseConsent, privacySignal, saveFailed } from './index'

const blocked = privacySignal()
</script>

<template>
  <details class="privacy">
    <summary>{{ english ? 'Privacy & analytics' : '隐私与访问统计' }}</summary>
    <p v-if="english">
      Analytics are on by default. Formami (Global) receives page categories,
      referral groups, language, screen size, version, engagement, CSV requests and selected outbound clicks.
      Network requests expose IP and browser information to the service, which may derive a region and device type.
      Session and visit identifiers link page views and actions without tying them to an account.
      We do not send search terms or project content. Formami retains these records long term with no fixed expiry.
      Turning analytics off stops future collection in this browser without deleting earlier records.
      All features remain available. Clearing site data resets your preference.
    </p>
    <p v-else>
      本站默认使用海外 Formami 统计访问情况，帮助我们改善浏览与阅读体验。统计页面类别、来源分类、语言、屏幕尺寸、版本、阅读活跃度、
      CSV 下载意向和部分外链点击。服务端可根据网络请求中的 IP 和浏览器信息推断地区及设备类型。
      会话和访问标识可关联浏览路径与操作，不绑定账号，也不发送搜索词或项目内容。
      Formami 长期保存这些记录，不设固定到期日。你的选择保存在本浏览器，直到更改或清除。
      关闭后，本浏览器将停止后续采集，所有功能仍可使用。历史记录不会自动删除。清除站点数据会恢复默认设置。
    </p>
    <p v-if="blocked">{{ english ? 'Disabled by browser privacy settings.' : '浏览器隐私设置已禁用统计。' }}</p>
    <button v-else-if="analyticsEnabled" type="button" @click="chooseConsent('withdrawn')">
      {{ english ? 'Turn off analytics and reload' : '关闭统计并刷新' }}
    </button>
    <button v-else type="button" @click="chooseConsent('granted')">
      {{ english ? 'Turn on analytics' : '开启统计' }}
    </button>
    <p v-if="saveFailed" role="status">{{ english ? 'This setting only applies to this page. Your browser could not save it.' : '浏览器未能保存设置，本次选择仅在当前页面生效。' }}</p>
  </details>
</template>

<style scoped>
.privacy { max-width: 34rem; line-height: 1.65; }
summary, button { cursor: pointer; }
button { background: var(--surface); color: var(--ink); padding: 8px 14px; border: 1px solid var(--line-strong); border-radius: 6px; margin-right: 8px; }
</style>
