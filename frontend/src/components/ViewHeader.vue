<script setup lang="ts">
defineProps<{ title: string; subtitle?: string }>()
</script>

<template>
  <header class="vh">
    <!-- Marca: três camadas sedimentares com os padrões das litologias -->
    <svg class="mark" width="32" height="32" viewBox="0 0 32 32" aria-hidden="true">
      <rect width="32" height="32" rx="7" fill="#17242b" />
      <rect x="6" y="7" width="20" height="5" rx="1" fill="#c89b2c" />
      <circle cx="9" cy="9.5" r="0.9" fill="#fff" fill-opacity="0.8" />
      <circle cx="13" cy="9.5" r="0.9" fill="#fff" fill-opacity="0.8" />
      <circle cx="17" cy="9.5" r="0.9" fill="#fff" fill-opacity="0.8" />
      <circle cx="21" cy="9.5" r="0.9" fill="#fff" fill-opacity="0.8" />
      <rect x="6" y="13.5" width="20" height="5" rx="1" fill="#5b6c77" />
      <path d="M8 16h5M15 16h5M22 16h2" stroke="#fff" stroke-opacity="0.75" stroke-width="1" />
      <rect x="6" y="20" width="20" height="5" rx="1" fill="#7f8c3a" />
      <circle cx="9" cy="22.5" r="0.9" fill="#fff" fill-opacity="0.8" />
      <path d="M12 22.5h4M19 22.5h4" stroke="#fff" stroke-opacity="0.75" stroke-width="1" />
    </svg>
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
.mark {
  flex: none;
  margin-right: calc(-1 * var(--space-12));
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
