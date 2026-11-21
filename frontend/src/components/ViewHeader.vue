<script setup lang="ts">
defineProps<{ title: string; subtitle?: string }>()
</script>

<template>
  <header class="vh">
    <div class="titles">
      <h1>{{ title }}</h1>
      <p v-if="subtitle">{{ subtitle }}</p>
    </div>
    <div v-if="$slots.default" class="middle"><slot /></div>
    <div class="right">
      <slot name="actions" />
      <span class="demo" title="Os valores sintéticos estão marcados em cada registro">Dados de demonstração</span>
    </div>
  </header>
</template>

<style scoped>
.vh {
  flex: none;
  display: flex;
  align-items: center;
  gap: var(--space-24);
  min-height: 60px;
  padding: var(--space-8) var(--space-20);
  background: var(--bg-surface);
  border-bottom: 1px solid var(--border-default);
}
.titles {
  flex: none;
}
h1 {
  font: var(--text-title);
}
.titles p {
  font: var(--text-caption);
  color: var(--text-secondary);
  margin-top: var(--space-2);
}
.middle {
  flex: 1;
  min-width: 0;
}
.right {
  margin-left: auto;
  display: flex;
  align-items: center;
  gap: var(--space-8);
}
.demo {
  height: 22px;
  padding: 0 var(--space-8);
  display: inline-flex;
  align-items: center;
  border: 1px dashed var(--border-strong);
  border-radius: var(--radius-sm);
  font: var(--text-caption);
  color: var(--text-secondary);
  white-space: nowrap;
}
</style>
