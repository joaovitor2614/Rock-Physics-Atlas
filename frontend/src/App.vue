<script setup lang="ts">
import ToastHost from '@/components/ToastHost.vue'
import ExplorerView from '@/views/ExplorerView.vue'
</script>

<template>
  <div class="shell">
    <main class="main">
      <ExplorerView />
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
