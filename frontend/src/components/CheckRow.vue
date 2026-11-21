<script setup lang="ts">
/** Linha de filtro com caixa de seleção, marcador opcional e contagem. */
import AppIcon from './AppIcon.vue'

withDefaults(defineProps<{ checked: boolean; label: string; count?: number; disabled?: boolean; note?: string }>(), {
  disabled: false,
})
const emit = defineEmits<{ toggle: [] }>()
</script>

<template>
  <label class="row" :class="{ disabled }">
    <input type="checkbox" class="sr-only" :checked="checked" :disabled="disabled" @change="emit('toggle')" />
    <span class="box" :class="{ on: checked }" aria-hidden="true">
      <AppIcon v-if="checked" name="check" :size="12" />
    </span>
    <slot name="marker" />
    <span class="label">{{ label }}</span>
    <span v-if="note" class="note">{{ note }}</span>
    <span v-else-if="count !== undefined" class="count">{{ count }}</span>
  </label>
</template>

<style scoped>
.row {
  display: flex;
  align-items: center;
  gap: var(--space-8);
  height: 28px;
  padding: 0 var(--space-6);
  margin: 0 calc(var(--space-6) * -1);
  border-radius: var(--radius-sm);
  cursor: pointer;
}
.row:hover:not(.disabled) {
  background: var(--bg-hover);
}
.row:has(input:focus-visible) {
  outline: 2px solid var(--border-focus);
}
.box {
  width: 16px;
  height: 16px;
  flex: none;
  display: grid;
  place-items: center;
  border: 1px solid var(--border-strong);
  border-radius: var(--radius-xs);
  background: var(--bg-surface);
  color: var(--text-inverse);
}
.box.on {
  background: var(--bg-accent);
  border-color: var(--bg-accent);
}
.label {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.count {
  font: var(--text-caption);
  color: var(--text-muted);
}
.note {
  font: var(--text-caption);
  color: var(--text-muted);
  font-style: italic;
}
.disabled {
  cursor: not-allowed;
  color: var(--text-muted);
}
.disabled .box {
  background: var(--bg-sunken);
}
</style>
