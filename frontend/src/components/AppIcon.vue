<script lang="ts">
/** Ícones de traço 1.6px em grade de 20px, desenhados para o app. */
export type IconName =
  | 'explore'
  | 'review'
  | 'search'
  | 'copy'
  | 'flag'
  | 'check'
  | 'alert'
  | 'x'
  | 'chevron-down'
  | 'chevron-right'
  | 'download'
  | 'file'
  | 'info'
  | 'reset'
  | 'dot'
  | 'clock'
  | 'table'

export const PATHS: Record<IconName, string> = {
  // Crossplot com pontos
  explore: 'M3 3v14h14 M7 12.5h.01 M10 9h.01 M13 6.5h.01 M9.5 13.5h.01 M14 10h.01',
  review: 'M3 5h14 M3 10h9 M3 15h6 M13.5 14.5l1.8 1.8 3.2-3.6',
  // Pilha de lâminas (camadas sedimentares)
  search: 'M9 15.5a6.5 6.5 0 1 0 0-13 6.5 6.5 0 0 0 0 13z M13.8 13.8 17.5 17.5',
  copy: 'M7 7h9.5v9.5H7z M13 7V3.5H3.5V13H7',
  flag: 'M4.5 17.5V3 M4.5 3.5h10l-2.2 3.8 2.2 3.7h-10',
  check: 'M4 10.5l4 4 8-9',
  alert: 'M10 3.5 17.5 16.5h-15L10 3.5z M10 8.5v3.5 M10 14.3h.01',
  x: 'M5 5l10 10 M15 5 5 15',
  'chevron-down': 'M5.5 8l4.5 4.5L14.5 8',
  'chevron-right': 'M8 5.5l4.5 4.5L8 14.5',
  download: 'M10 3v10 M6 9.5l4 4 4-4 M3.5 16.5h13',
  file: 'M5 2.5h6.5L15 6v11.5H5z M11.5 2.5V6H15 M7.5 10h5 M7.5 13h5',
  info: 'M10 17.5a7.5 7.5 0 1 0 0-15 7.5 7.5 0 0 0 0 15z M10 9v5 M10 6.2h.01',
  reset: 'M4 10a6 6 0 1 0 1.8-4.3 M4 3.5v3.5h3.5',
  dot: 'M10 11a1 1 0 1 0 0-2 1 1 0 0 0 0 2z',
  clock: 'M10 17.5a7.5 7.5 0 1 0 0-15 7.5 7.5 0 0 0 0 15z M10 6v4.2l2.8 1.8',
  table: 'M3 4h14v12H3z M3 8h14 M3 12h14 M8 4v12',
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
