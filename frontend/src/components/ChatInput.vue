<script setup lang="ts">
/**
 * Caixa do prompt: Enter envia, Shift+Enter quebra a linha.
 *
 * Com `disabled` (requisição em andamento) nada é enviado: o botão fica
 * desabilitado e mostra "Gerando…", e o Enter é ignorado. O textarea continua
 * editável para adiantar a próxima pergunta.
 */
import { nextTick, ref, watch } from 'vue'
import BaseButton from './BaseButton.vue'

const props = defineProps<{ disabled?: boolean }>()
const emit = defineEmits<{ submit: [text: string] }>()

const text = ref('')
const box = ref<HTMLTextAreaElement | null>(null)

function resize() {
  const el = box.value
  if (!el) return
  el.style.height = 'auto'
  el.style.height = `${Math.min(el.scrollHeight, 200)}px`
}

async function submit() {
  if (props.disabled || !text.value.trim()) return
  emit('submit', text.value)
  text.value = ''
  await nextTick()
  resize()
}

// Quando a resposta chega, o foco volta para a caixa.
watch(
  () => props.disabled,
  (now, before) => {
    if (before && !now) box.value?.focus()
  },
)

function onKeydown(e: KeyboardEvent) {
  if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) {
    e.preventDefault()
    submit()
  }
}
</script>

<template>
  <form class="input" @submit.prevent="submit">
    <textarea
      ref="box"
      v-model="text"
      rows="1"
      placeholder="Pergunte sobre o corpus… (ex.: Qual o Vp de arenitos saturados com salmoura?)"
      aria-label="Pergunta"
      @input="resize"
      @keydown="onKeydown"
    />
    <BaseButton type="submit" variant="primary" :disabled="disabled || !text.trim()" :aria-busy="disabled">
      {{ disabled ? 'Gerando…' : 'Enviar' }}
    </BaseButton>
  </form>
</template>

<style scoped>
.input {
  display: flex;
  align-items: flex-end;
  gap: var(--space-8);
  padding: var(--space-8);
  background: var(--bg-surface);
  border: 1px solid var(--border-default);
  border-radius: var(--radius-lg);
}
.input:focus-within {
  border-color: var(--border-focus);
}
textarea {
  flex: 1;
  resize: none;
  border: 0;
  outline: none;
  background: transparent;
  font: var(--text-body);
  padding: var(--space-6) var(--space-4);
  max-height: 200px;
}
</style>
