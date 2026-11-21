<script setup lang="ts">
import type { ValidationStatus } from '@/api/types'
import { STATUS_LABEL } from '@/api/vocab'
import AppIcon, { type IconName } from './AppIcon.vue'

withDefaults(defineProps<{ status: ValidationStatus; compact?: boolean; label?: string }>(), { compact: false })

const ICON: Record<ValidationStatus, IconName> = { ok: 'check', warn: 'alert', error: 'x', pending: 'clock' }
</script>

<template>
  <span
    class="badge"
    :class="[`is-${status}`, { compact }]"
    :title="compact ? (label ?? STATUS_LABEL[status]) : undefined"
  >
    <AppIcon :name="ICON[status]" :size="compact ? 14 : 12" />
    <span :class="{ 'sr-only': compact }">{{ label ?? STATUS_LABEL[status] }}</span>
  </span>
</template>

<style scoped>
.badge {
  display: inline-flex;
  align-items: center;
  gap: var(--space-4);
  height: 20px;
  padding: 0 var(--space-6) 0 var(--space-4);
  border-radius: var(--radius-sm);
  font: var(--text-caption-strong);
  white-space: nowrap;
}
.compact {
  width: 22px;
  justify-content: center;
  padding: 0;
}
.is-ok {
  color: var(--status-ok);
  background: var(--status-ok-weak);
}
.is-warn {
  color: var(--status-warn);
  background: var(--status-warn-weak);
}
.is-error {
  color: var(--status-error);
  background: var(--status-error-weak);
}
.is-pending {
  color: var(--text-secondary);
  background: var(--bg-sunken);
  box-shadow: inset 0 0 0 1px var(--border-default);
}
.compact.is-ok,
.compact.is-warn,
.compact.is-error,
.compact.is-pending {
  background: transparent;
  box-shadow: none;
}
</style>
