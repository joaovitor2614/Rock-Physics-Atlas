<script setup lang="ts">
import { RouterView } from 'vue-router'
import NavRail from '@/components/NavRail.vue'
import ToastHost from '@/components/ToastHost.vue'
</script>

<template>
  <div class="shell">
    <NavRail />
    <main class="main">
      <RouterView />
    </main>
    <ToastHost />
  </div>
</template>

<style scoped>
.shell {
  display: flex;
  height: 100%;
  min-width: 1180px;
}
.main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
}
</style>
