<script setup lang="ts">
import { computed } from 'vue'

import { formatGeneratedAt, type PrimaryLinkHealth } from '@/data/serving'

const props = defineProps<{
  health: PrimaryLinkHealth
}>()

const statusCopy = {
  not_checked: '尚未检查可达性',
  reachable: '已检查可达',
  restricted: '站点存在，限制自动检查',
  pending_recheck: '最近检查异常，待复查',
  confirmed_unreachable: '已确认失效，仍可尝试',
  unsafe: '安全策略禁止打开',
} satisfies Record<PrimaryLinkHealth['status'], string>

const label = computed(() => statusCopy[props.health.status])
const checkedAt = computed(() =>
  props.health.checked_at ? `检查于 ${formatGeneratedAt(props.health.checked_at)}` : '',
)
</script>

<template>
  <p class="link-health" :class="`link-health--${health.status}`">
    <span class="link-health__marker" aria-hidden="true"></span>
    <span>{{ label }}</span>
    <time v-if="checkedAt" :datetime="health.checked_at ?? undefined">{{ checkedAt }}</time>
  </p>
</template>

<style scoped>
.link-health {
  display: flex;
  gap: 7px;
  align-items: center;
  margin: 0;
  color: var(--ink-faint);
  font-size: 11px;
}

.link-health__marker {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--ink-faint);
  flex: 0 0 auto;
}

.link-health time::before {
  margin-right: 7px;
  content: '·';
}

.link-health--reachable .link-health__marker {
  background: var(--olive);
}

.link-health--restricted .link-health__marker,
.link-health--pending_recheck .link-health__marker {
  background: var(--gold);
}

.link-health--confirmed_unreachable,
.link-health--unsafe {
  color: var(--orange);
}

.link-health--confirmed_unreachable .link-health__marker,
.link-health--unsafe .link-health__marker {
  background: var(--orange);
}

@media (max-width: 640px) {
  .link-health {
    align-items: flex-start;
    flex-wrap: wrap;
  }

  .link-health time {
    flex-basis: 100%;
    padding-left: 14px;
  }

  .link-health time::before {
    content: none;
  }
}
</style>
