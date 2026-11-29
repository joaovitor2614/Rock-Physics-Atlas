<script setup lang="ts">
/** Chat no centro e, à direita, os artigos com hits da última resposta. */
import { nextTick, ref, watch } from 'vue'
import ArticlesPanel from '@/components/ArticlesPanel.vue'
import ChatInput from '@/components/ChatInput.vue'
import ChatMessage from '@/components/ChatMessage.vue'
import EmptyState from '@/components/EmptyState.vue'
import { useChat } from '@/composables/useChat'

const { messages, loading, articles, send } = useChat()

const scroller = ref<HTMLElement | null>(null)
// Rola para o fim a cada mensagem nova e quando a resposta chega.
watch(
  () => [messages.value.length, loading.value],
  async () => {
    await nextTick()
    scroller.value?.scrollTo({ top: scroller.value.scrollHeight, behavior: 'smooth' })
  },
)
</script>

<template>
  <div class="chat-view">
    <section class="chat">
      <header class="top"><h1>RockPhys Atlas</h1></header>

      <div ref="scroller" class="messages">
        <EmptyState v-if="!messages.length" icon="search" title="Pergunte sobre o corpus">
          A resposta cita os trechos dos artigos de onde saiu, e a barra à direita mostra esses artigos.
        </EmptyState>
        <ChatMessage v-for="m in messages" :key="m.id" :message="m" />
      </div>

      <footer class="composer">
        <ChatInput :disabled="loading" @submit="send" />
      </footer>
    </section>

    <ArticlesPanel :articles="articles" :loading="loading" />
  </div>
</template>

<style scoped>
.chat-view {
  display: flex;
  height: 100%;
  min-height: 0;
}
.chat {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
}
.top {
  height: var(--topbar-height);
  display: flex;
  align-items: center;
  padding: 0 var(--space-24);
  border-bottom: 1px solid var(--border-default);
  background: var(--bg-surface);
}
h1 {
  font: var(--text-heading);
}
.messages {
  flex: 1;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: var(--space-12);
  padding: var(--space-24);
}
.messages > .empty {
  margin: auto;
}
.composer {
  padding: 0 var(--space-24) var(--space-24);
}
</style>
