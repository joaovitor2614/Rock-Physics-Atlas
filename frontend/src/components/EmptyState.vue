<script setup lang="ts">
import type { IconName } from '@/types/icon'
import AppIcon from './AppIcon.vue'

withDefaults(defineProps<{ icon?: IconName; title: string; tone?: 'neutral' | 'error' }>(), {
  icon: 'info',
  tone: 'neutral',
})
</script>

<template>
  <div class="empty" :class="`t-${tone}`" role="status">
    <span class="glyph"><AppIcon :name="icon" :size="18" /></span>
    <h3>{{ title }}</h3>
    <p v-if="$slots.default"><slot /></p>
    <div v-if="$slots.actions" class="actions"><slot name="actions" /></div>
  </div>
</template>

<style scoped>
.empty {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: var(--space-8);
  max-width: 420px;
  padding: var(--space-24);
}
.glyph {
  width: 32px;
  height: 32px;
  display: grid;
  place-items: center;
  border-radius: var(--radius-md);
  background: var(--bg-sunken);
  color: var(--text-secondary);
  border: 1px solid var(--border-default);
}
.t-error .glyph {
  background: var(--status-error-weak);
  color: var(--status-error);
  border-color: #ecc7c3;
}
h3 {
  font: var(--text-heading);
}
p {
  font: var(--text-body);
  color: var(--text-secondary);
}
.actions {
  display: flex;
  gap: var(--space-8);
  margin-top: var(--space-4);
}
</style>
