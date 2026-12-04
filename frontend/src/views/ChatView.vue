<script setup lang="ts">
/** Chat no centro e, à direita, os artigos com hits da última resposta. */
import { nextTick, ref, watch } from 'vue'
import logoUrl from '../../assets/logos/testemunho-lockup.svg'
import ArticlesPanel from '@/components/ArticlesPanel.vue'
import ChatInput from '@/components/ChatInput.vue'
import ChatMessage from '@/components/ChatMessage.vue'
import EmptyState from '@/components/EmptyState.vue'
import { useChat } from '@/composables/useChat'

const { messages, loading, latest, articles, send, stop } = useChat()

const scroller = ref<HTMLElement | null>(null)
// Acompanha o fim da conversa, a menos que o usuário tenha rolado para cima.
let pinned = true
let lastTop = 0

function onScroll() {
  const el = scroller.value
  if (!el) return
  if (el.scrollHeight - el.scrollTop - el.clientHeight < 48) pinned = true
  else if (el.scrollTop < lastTop) pinned = false
  lastTop = el.scrollTop
}

async function scrollToEnd(behavior: ScrollBehavior) {
  await nextTick()
  scroller.value?.scrollTo({ top: scroller.value.scrollHeight, behavior })
}

// Uma pergunta nova sempre volta para o fim.
watch(
  () => messages.value.length,
  () => {
    pinned = true
    scrollToEnd('smooth')
  },
)
// A resposta cresce aos poucos e, no fim, ganha avisos e rodapé.
watch(
  () => [latest.value?.text.length, latest.value?.status],
  () => {
    if (pinned) scrollToEnd('auto')
  },
)
</script>

<template>
  <div class="chat-view">
    <section class="chat">
      <header class="top">
        <h1><img class="logo" :src="logoUrl" alt="RockPhys Atlas" /></h1>
      </header>

      <div ref="scroller" class="messages" @scroll.passive="onScroll">
        <EmptyState v-if="!messages.length" icon="search" title="Pergunte sobre o corpus">
          A resposta cita os trechos dos artigos de onde saiu, e a barra à direita mostra esses artigos.
        </EmptyState>
        <ChatMessage v-for="m in messages" :key="m.id" :message="m" />
      </div>

      <footer class="composer">
        <ChatInput :busy="loading" @submit="send" @stop="stop" />
      </footer>
    </section>

    <ArticlesPanel
      :articles="articles"
      :answer-id="latest?.id"
      :answer-status="latest?.status"
    />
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
.logo {
  display: block;
  height: 36px;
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
