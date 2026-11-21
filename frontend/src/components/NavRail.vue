<script setup lang="ts">
import { RouterLink } from 'vue-router'
import { REVIEW_ITEMS } from '@/api/mock'
import AppIcon, { type IconName } from './AppIcon.vue'

const items: { to: string; name: string; label: string; icon: IconName; badge?: number }[] = [
  { to: '/', name: 'explore', label: 'Explorar', icon: 'explore' },
  { to: '/revisao', name: 'review', label: 'Revisão', icon: 'review', badge: REVIEW_ITEMS.length },
  { to: '/corpus', name: 'corpus', label: 'Corpus', icon: 'corpus' },
  { to: '/avaliacao', name: 'eval', label: 'Avaliação', icon: 'eval' },
]
</script>

<template>
  <nav class="rail" aria-label="Principal">
    <RouterLink to="/" class="brand" aria-label="RockPhys Atlas, início">
      <!-- Marca: três camadas sedimentares com os padrões das litologias -->
      <svg width="32" height="32" viewBox="0 0 32 32" aria-hidden="true">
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
    </RouterLink>

    <ul>
      <li v-for="i in items" :key="i.name">
        <RouterLink :to="i.to" class="item" :class="{ exact: i.to === '/' }">
          <span class="icon-wrap">
            <AppIcon :name="i.icon" :size="20" />
            <span v-if="i.badge" class="badge" :aria-label="`${i.badge} pendentes`">{{ i.badge }}</span>
          </span>
          <span class="label">{{ i.label }}</span>
        </RouterLink>
      </li>
    </ul>

    <RouterLink to="/sistema" class="item bottom">
      <AppIcon name="system" :size="20" />
      <span class="label">Sistema</span>
    </RouterLink>
  </nav>
</template>

<style scoped>
.rail {
  width: var(--rail-width);
  flex: none;
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: var(--space-12) 0;
  background: var(--bg-inverse);
  color: #b9c6cc;
}
.brand {
  margin-bottom: var(--space-16);
}
ul {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
}
.item {
  width: 60px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: var(--space-4);
  padding: var(--space-8) 0 var(--space-6);
  border-radius: var(--radius-md);
  color: inherit;
}
.item:hover {
  text-decoration: none;
  color: #fff;
  background: rgb(255 255 255 / 0.06);
}
.item.router-link-active:not(.exact),
.item.exact.router-link-exact-active {
  color: #fff;
  background: rgb(255 255 255 / 0.1);
  box-shadow: inset 2px 0 0 #7fb6cc;
}
.label {
  font: var(--text-micro);
}
.icon-wrap {
  position: relative;
}
.badge {
  position: absolute;
  top: -6px;
  right: -12px;
  min-width: 18px;
  height: 16px;
  padding: 0 4px;
  border-radius: 8px;
  background: #d9a441;
  color: #17242b;
  font: 600 10px/16px var(--font-ui);
  text-align: center;
}
.bottom {
  margin-top: auto;
}
</style>
