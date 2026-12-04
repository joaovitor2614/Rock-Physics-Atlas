<script setup lang="ts">
import ChatView from '@/views/ChatView.vue'
</script>

<template>
  <div class="shell">
    <main class="main">
      <ChatView />
    </main>
  </div>
</template>

<style scoped>
.shell {
  display: flex;
  height: 100%;
  min-width: 960px;
}
.main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
}
</style>
