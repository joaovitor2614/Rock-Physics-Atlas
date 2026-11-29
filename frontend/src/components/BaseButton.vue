<script setup lang="ts">
import type { IconName } from '@/types/icon'
import AppIcon from './AppIcon.vue'

withDefaults(
  defineProps<{
    variant?: 'primary' | 'secondary' | 'ghost' | 'danger'
    size?: 'sm' | 'md'
    icon?: IconName
    iconRight?: IconName
    disabled?: boolean
    type?: 'button' | 'submit'
    kbd?: string
    /** Obrigatório quando o botão só tem ícone. */
    label?: string
  }>(),
  { variant: 'secondary', size: 'md', type: 'button' },
)
</script>

<template>
  <button
    :type="type"
    class="btn"
    :class="[`v-${variant}`, `s-${size}`, { 'icon-only': !$slots.default }]"
    :disabled="disabled"
    :aria-label="label"
    :title="label"
  >
    <AppIcon v-if="icon" :name="icon" :size="size === 'sm' ? 14 : 16" />
    <span v-if="$slots.default"><slot /></span>
    <kbd v-if="kbd">{{ kbd }}</kbd>
    <AppIcon v-if="iconRight" :name="iconRight" :size="size === 'sm' ? 14 : 16" />
  </button>
</template>

<style scoped>
.btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: var(--space-6);
  border: 1px solid transparent;
  border-radius: var(--radius-sm);
  font: var(--text-ui-strong);
  white-space: nowrap;
  transition:
    background-color 120ms,
    border-color 120ms;
}
.s-md {
  height: 32px;
  padding: 0 var(--space-12);
}
.s-sm {
  height: 26px;
  padding: 0 var(--space-8);
  font: var(--text-caption-strong);
}
.icon-only.s-md {
  width: 32px;
  padding: 0;
}
.icon-only.s-sm {
  width: 26px;
  padding: 0;
}
.v-primary {
  background: var(--bg-accent);
  color: var(--text-inverse);
}
.v-primary:hover:not(:disabled) {
  background: var(--bg-accent-hover);
}
.v-secondary {
  background: var(--bg-surface);
  color: var(--text-primary);
  border-color: var(--border-default);
}
.v-secondary:hover:not(:disabled) {
  border-color: var(--border-strong);
  background: var(--bg-hover);
}
.v-ghost {
  background: transparent;
  color: var(--text-secondary);
}
.v-ghost:hover:not(:disabled) {
  background: var(--bg-hover);
  color: var(--text-primary);
}
.v-danger {
  background: var(--bg-surface);
  color: var(--status-error);
  border-color: #e3b9b6;
}
.v-danger:hover:not(:disabled) {
  background: var(--status-error-weak);
}
.btn:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}
kbd {
  font: var(--text-micro);
  min-width: 18px;
  height: 18px;
  padding: 0 4px;
  display: inline-grid;
  place-items: center;
  border-radius: var(--radius-xs);
  background: rgb(23 36 43 / 0.07);
  color: inherit;
}
.v-primary kbd {
  background: rgb(255 255 255 / 0.18);
}
</style>
