<script setup lang="ts">
withDefaults(
  defineProps<{
    disabled?: boolean
    type?: 'button' | 'submit'
  }>(),
  { type: 'button' },
)
</script>

<template>
  <button :type="type" class="btn" :disabled="disabled">
    <slot />
  </button>
</template>

<style scoped>
.btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  height: 32px;
  padding: 0 var(--space-12);
  border: 1px solid transparent;
  border-radius: var(--radius-sm);
  background: var(--bg-accent);
  color: var(--text-inverse);
  font: var(--text-ui-strong);
  white-space: nowrap;
  transition: background-color 120ms;
}
.btn:hover:not(:disabled) {
  background: var(--bg-accent-hover);
}
.btn:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}
</style>
