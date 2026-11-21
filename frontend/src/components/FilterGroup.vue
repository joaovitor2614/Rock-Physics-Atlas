<script setup lang="ts">
import { ref } from 'vue'
import AppIcon from './AppIcon.vue'

const props = withDefaults(defineProps<{ title: string; modified?: boolean; open?: boolean }>(), { open: true })
const emit = defineEmits<{ reset: [] }>()
const isOpen = ref(props.open)
</script>

<template>
  <section class="group">
    <header>
      <button class="toggle" :aria-expanded="isOpen" @click="isOpen = !isOpen">
        <AppIcon :name="isOpen ? 'chevron-down' : 'chevron-right'" :size="14" />
        <h3>{{ title }}</h3>
        <span v-if="modified" class="dot" aria-label="filtro alterado" />
      </button>
      <button v-if="modified" class="reset" @click="emit('reset')">Limpar</button>
    </header>
    <div v-show="isOpen" class="body">
      <slot />
    </div>
  </section>
</template>

<style scoped>
.group {
  padding: var(--space-12) var(--space-16);
  border-bottom: 1px solid var(--border-subtle);
}
header {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.toggle {
  display: flex;
  align-items: center;
  gap: var(--space-6);
  border: 0;
  background: none;
  padding: 0;
  color: var(--text-secondary);
}
h3 {
  font: var(--text-ui-strong);
  color: var(--text-primary);
}
.dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--bg-accent);
}
.reset {
  border: 0;
  background: none;
  padding: 0;
  font: var(--text-caption);
  color: var(--text-accent);
}
.body {
  margin-top: var(--space-8);
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
}
</style>
