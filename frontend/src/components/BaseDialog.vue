<script setup lang="ts">
/** Diálogo modal sobre o <dialog> nativo: foco preso e Esc já funcionam. */
import { ref, watch } from 'vue'
import BaseButton from './BaseButton.vue'

const props = defineProps<{ open: boolean; title: string; description?: string; width?: number }>()
const emit = defineEmits<{ close: [] }>()
const el = ref<HTMLDialogElement | null>(null)

watch(
  () => props.open,
  (open) => {
    if (!el.value) return
    if (open && !el.value.open) el.value.showModal()
    if (!open && el.value.open) el.value.close()
  },
  { flush: 'post' },
)
</script>

<template>
  <dialog
    ref="el"
    class="dialog"
    :style="{ width: `${width ?? 520}px` }"
    :aria-label="title"
    @close="emit('close')"
    @click.self="emit('close')"
  >
    <div class="inner">
      <header>
        <div>
          <h2>{{ title }}</h2>
          <p v-if="description">{{ description }}</p>
        </div>
        <BaseButton variant="ghost" size="sm" icon="x" label="Fechar" @click="emit('close')" />
      </header>
      <div class="body"><slot /></div>
      <footer v-if="$slots.footer"><slot name="footer" /></footer>
    </div>
  </dialog>
</template>

<style scoped>
.dialog {
  padding: 0;
  border: 0;
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-dialog);
  background: var(--bg-surface);
  color: var(--text-primary);
  max-width: calc(100vw - 32px);
}
.dialog::backdrop {
  background: rgb(23 36 43 / 0.36);
}
.inner {
  display: flex;
  flex-direction: column;
}
header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: var(--space-16);
  padding: var(--space-20) var(--space-20) 0;
}
h2 {
  font: var(--text-title);
}
header p {
  margin-top: var(--space-4);
  font: var(--text-body);
  color: var(--text-secondary);
}
.body {
  padding: var(--space-16) var(--space-20) var(--space-20);
}
footer {
  display: flex;
  justify-content: flex-end;
  gap: var(--space-8);
  padding: var(--space-12) var(--space-20);
  border-top: 1px solid var(--border-subtle);
  background: var(--bg-sunken);
  border-radius: 0 0 var(--radius-lg) var(--radius-lg);
}
</style>
