<script lang="ts">
/** Ícones de traço 1.6px em grade de 20px, desenhados para o app. */
import type { IconName } from '@/types/icon'

export const PATHS: Record<IconName, string> = {
  search: 'M9 15.5a6.5 6.5 0 1 0 0-13 6.5 6.5 0 0 0 0 13z M13.8 13.8 17.5 17.5',
  alert: 'M10 3.5 17.5 16.5h-15L10 3.5z M10 8.5v3.5 M10 14.3h.01',
  'chevron-down': 'M5.5 8l4.5 4.5L14.5 8',
  'chevron-right': 'M8 5.5l4.5 4.5L8 14.5',
  file: 'M5 2.5h6.5L15 6v11.5H5z M11.5 2.5V6H15 M7.5 10h5 M7.5 13h5',
  info: 'M10 17.5a7.5 7.5 0 1 0 0-15 7.5 7.5 0 0 0 0 15z M10 9v5 M10 6.2h.01',
  clock: 'M10 17.5a7.5 7.5 0 1 0 0-15 7.5 7.5 0 0 0 0 15z M10 6v4.2l2.8 1.8',
}
</script>

<script setup lang="ts">
const props = withDefaults(defineProps<{ name: IconName; size?: number; label?: string }>(), { size: 16 })
</script>

<template>
  <svg
    :width="props.size"
    :height="props.size"
    viewBox="0 0 20 20"
    fill="none"
    stroke="currentColor"
    stroke-width="1.6"
    stroke-linecap="round"
    stroke-linejoin="round"
    :role="props.label ? 'img' : undefined"
    :aria-label="props.label"
    :aria-hidden="props.label ? undefined : 'true'"
    class="icon"
  >
    <path :d="PATHS[props.name]" />
  </svg>
</template>

<style scoped>
.icon {
  flex: none;
  display: block;
}
</style>
