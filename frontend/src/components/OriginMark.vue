<script setup lang="ts">
/** Medido = marcador cheio; citado = anel vazado. Mesma codificação do crossplot. */
import type { Origin } from '@/api/types'
import { ORIGIN_LABEL } from '@/api/vocab'

withDefaults(defineProps<{ origin: Origin; showLabel?: boolean; color?: string }>(), {
  showLabel: true,
  color: 'var(--text-primary)',
})
</script>

<template>
  <span class="origin">
    <svg width="10" height="10" viewBox="0 0 10 10" aria-hidden="true">
      <circle v-if="origin === 'measured'" cx="5" cy="5" r="4" :fill="color" />
      <circle v-else cx="5" cy="5" r="3.4" fill="none" :stroke="color" stroke-width="1.6" />
    </svg>
    <span v-if="showLabel">{{ ORIGIN_LABEL[origin] }}</span>
    <span v-else class="sr-only">{{ ORIGIN_LABEL[origin] }}</span>
  </span>
</template>

<style scoped>
.origin {
  display: inline-flex;
  align-items: center;
  gap: var(--space-6);
  white-space: nowrap;
}
</style>
