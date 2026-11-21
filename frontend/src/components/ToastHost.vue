<script setup lang="ts">
import { useToast } from '@/composables/useToast'
import AppIcon from './AppIcon.vue'

const { toasts, dismiss } = useToast()
</script>

<template>
  <div class="host" aria-live="polite">
    <div v-for="t in toasts" :key="t.id" class="toast" :class="`t-${t.tone}`">
      <AppIcon :name="t.tone === 'error' ? 'alert' : t.tone === 'ok' ? 'check' : 'info'" :size="16" />
      <span>{{ t.message }}</span>
      <button aria-label="Dispensar" @click="dismiss(t.id)"><AppIcon name="x" :size="14" /></button>
    </div>
  </div>
</template>

<style scoped>
.host {
  position: fixed;
  bottom: var(--space-20);
  left: 50%;
  transform: translateX(-50%);
  display: flex;
  flex-direction: column;
  gap: var(--space-8);
  z-index: 50;
}
.toast {
  display: flex;
  align-items: center;
  gap: var(--space-8);
  min-width: 280px;
  padding: var(--space-8) var(--space-8) var(--space-8) var(--space-12);
  border-radius: var(--radius-md);
  background: var(--bg-inverse);
  color: var(--text-inverse);
  box-shadow: var(--shadow-float);
  font: var(--text-ui);
  animation: rise 160ms ease-out;
}
.t-ok svg:first-child {
  color: #8fd1a8;
}
.t-error svg:first-child {
  color: #f0a39b;
}
.toast span {
  flex: 1;
}
button {
  border: 0;
  background: none;
  color: #b9c6cc;
  padding: 4px;
  border-radius: var(--radius-xs);
}
button:hover {
  color: #fff;
}
@keyframes rise {
  from {
    opacity: 0;
    transform: translateY(6px);
  }
}
</style>
