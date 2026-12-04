<script setup lang="ts">
/** Uma mensagem do chat: a pergunta do usuário ou a resposta do RAG. */
import { computed } from 'vue'
import type { ChatMessage as Message } from '@/types/chat'
import AppIcon from './AppIcon.vue'

const props = defineProps<{ message: Message }>()

type Seg = { text: string; cite: boolean }

/** Separa os marcadores [n] e [n, m] para destacá-los no texto. */
const segments = computed<Seg[]>(() =>
  props.message.text
    .split(/(\[\d+(?:\s*,\s*\d+)*\])/)
    .filter((s) => s !== '')
    .map((s) => ({ text: s, cite: /^\[\d/.test(s) })),
)

const busy = computed(() => props.message.status === 'searching' || props.message.status === 'generating')

/** Estado enquanto a resposta não termina. Muda poucas vezes: pode ser anunciado. */
const progress = computed(() => {
  if (props.message.status === 'searching') return 'Buscando trechos…'
  if (props.message.status !== 'generating') return ''
  if (props.message.retryReason && !props.message.text) return props.message.retryReason
  return props.message.text ? 'Gerando… citações e números ainda não verificados.' : 'Gerando a resposta…'
})

const res = computed(() => props.message.response)
const seconds = computed(() =>
  res.value ? ((res.value.timings.search_ms + res.value.timings.generation_ms) / 1000).toFixed(1).replace('.', ',') : '',
)
</script>

<template>
  <article class="msg" :class="`r-${message.role}`" :aria-busy="busy || undefined">
    <header class="who">{{ message.role === 'user' ? 'Você' : 'RockPhys Atlas' }}</header>

    <p v-if="message.role === 'user'" class="text">{{ message.text }}</p>

    <template v-else>
      <p v-if="message.text" class="text">
        <template v-for="(s, i) in segments" :key="i">
          <span v-if="s.cite" class="cite">{{ s.text }}</span>
          <template v-else>{{ s.text }}</template>
        </template>
      </p>

      <p v-if="busy" class="text pending" role="status">
        <AppIcon name="clock" :size="14" /> {{ progress }}
      </p>

      <p v-if="message.status === 'stopped'" class="note warn" role="status">
        <AppIcon name="info" :size="14" />
        {{ message.text ? 'Geração interrompida: resposta incompleta e não verificada.' : 'Geração interrompida.' }}
      </p>

      <template v-if="message.status === 'error'">
        <p class="text error" role="alert"><AppIcon name="alert" :size="14" /> {{ message.error }}</p>
        <p v-if="message.text" class="note warn">
          <AppIcon name="info" :size="14" /> O texto acima está incompleto e não foi verificado.
        </p>
      </template>

      <template v-if="res">
        <p v-if="res.insufficient_context" class="note warn">
          <AppIcon name="info" :size="14" /> Os trechos recuperados não bastam para responder por completo.
        </p>
        <ul v-if="res.warnings.length" class="note warn warnings">
          <li v-for="(w, i) in res.warnings" :key="i"><AppIcon name="alert" :size="14" /> {{ w }}</li>
        </ul>
        <footer class="meta">{{ res.model }} · {{ seconds }} s</footer>
      </template>
    </template>
  </article>
</template>

<style scoped>
.msg {
  max-width: 720px;
  padding: var(--space-12) var(--space-16);
  border-radius: var(--radius-lg);
  border: 1px solid var(--border-subtle);
  background: var(--bg-surface);
  display: flex;
  flex-direction: column;
  gap: var(--space-8);
}
.r-user {
  align-self: flex-end;
  background: var(--bg-accent-weak);
  border-color: transparent;
}
.r-assistant {
  align-self: flex-start;
}
.who {
  font: var(--text-caption-strong);
  color: var(--text-secondary);
}
.text {
  font: var(--text-body);
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}
.pending,
.error {
  display: flex;
  align-items: center;
  gap: var(--space-6);
}
.pending {
  color: var(--text-muted);
}
.error {
  color: var(--status-error);
}
.cite {
  font: var(--text-caption-strong);
  color: var(--text-accent);
  background: var(--bg-accent-weak);
  border-radius: var(--radius-xs);
  padding: 0 var(--space-2);
}
.note {
  font: var(--text-caption);
  border-radius: var(--radius-sm);
  padding: var(--space-6) var(--space-8);
  display: flex;
  align-items: center;
  gap: var(--space-6);
}
.warn {
  color: var(--status-warn);
  background: var(--status-warn-weak);
}
.warnings {
  margin: 0;
  list-style: none;
  flex-direction: column;
  align-items: stretch;
}
.warnings li {
  display: flex;
  align-items: center;
  gap: var(--space-6);
}
.meta {
  font: var(--text-caption);
  color: var(--text-muted);
}
</style>
