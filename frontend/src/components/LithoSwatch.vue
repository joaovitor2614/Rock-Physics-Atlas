<script setup lang="ts">
/**
 * Amostra de litologia com o padrão gráfico usado em perfis litológicos
 * (inspirado na convenção FGDC): pontos para arenito, traços para folhelho.
 * O padrão garante que a litologia seja legível sem depender só da cor.
 */
import { computed, useId } from 'vue'
import type { Lithology } from '@/api/types'

const props = withDefaults(defineProps<{ lithology: Lithology; size?: number; rounded?: boolean }>(), {
  size: 14,
  rounded: true,
})
const uid = useId()
const pid = computed(() => `lp-${uid}`)
const color = computed(() => `var(--litho-${props.lithology})`)
</script>

<template>
  <svg :width="size" :height="size" :viewBox="`0 0 ${size} ${size}`" aria-hidden="true" class="swatch">
    <defs>
      <pattern :id="pid" width="6" height="6" patternUnits="userSpaceOnUse">
        <rect width="6" height="6" :fill="color" />
        <template v-if="lithology === 'sandstone'">
          <circle cx="1.5" cy="1.5" r="0.75" fill="#fff" fill-opacity="0.85" />
          <circle cx="4.5" cy="4.5" r="0.75" fill="#fff" fill-opacity="0.85" />
        </template>
        <template v-else-if="lithology === 'unconsolidated'">
          <circle cx="3" cy="3" r="1.3" fill="none" stroke="#fff" stroke-opacity="0.9" stroke-width="0.7" />
        </template>
        <template v-else-if="lithology === 'shaly-sand'">
          <circle cx="1.5" cy="1.5" r="0.7" fill="#fff" fill-opacity="0.85" />
          <path d="M3 4.5h3" stroke="#fff" stroke-opacity="0.85" stroke-width="0.8" />
        </template>
        <template v-else-if="lithology === 'siltstone'">
          <path d="M0 1.5h2.5" stroke="#fff" stroke-opacity="0.85" stroke-width="0.8" />
          <circle cx="4.5" cy="1.5" r="0.6" fill="#fff" fill-opacity="0.85" />
          <path d="M3 4.5h3" stroke="#fff" stroke-opacity="0.85" stroke-width="0.8" />
          <circle cx="1.2" cy="4.5" r="0.6" fill="#fff" fill-opacity="0.85" />
        </template>
        <template v-else-if="lithology === 'shale'">
          <path d="M0 1.5h4 M2 4.5h4" stroke="#fff" stroke-opacity="0.8" stroke-width="0.8" />
        </template>
        <template v-else>
          <path d="M0 0.5h6 M0 3.5h6 M3 0.5v3 M0.5 3.5v3" stroke="#fff" stroke-opacity="0.8" stroke-width="0.7" />
        </template>
      </pattern>
    </defs>
    <rect :width="size" :height="size" :rx="rounded ? 2 : 0" :fill="`url(#${pid})`" />
  </svg>
</template>

<style scoped>
.swatch {
  flex: none;
  display: block;
}
</style>
