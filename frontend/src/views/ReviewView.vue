<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { REVIEW_ITEMS, docById } from '@/api/mock'
import type { ReviewItem } from '@/api/types'
import { REVIEW_REASON_LABEL } from '@/api/vocab'
import { useToast } from '@/composables/useToast'
import BaseButton from '@/components/BaseButton.vue'
import EmptyState from '@/components/EmptyState.vue'
import SegmentedControl from '@/components/SegmentedControl.vue'
import SourceSnippet from '@/components/SourceSnippet.vue'
import StatusBadge from '@/components/StatusBadge.vue'
import ViewHeader from '@/components/ViewHeader.vue'

type Decision = 'approved' | 'corrected' | 'rejected'
const route = useRoute()
const { push } = useToast()

const items = REVIEW_ITEMS
const decisions = reactive<Record<string, Decision>>({})
const show = ref<'pending' | 'all'>('pending')
const list = computed(() => items.filter((i) => show.value === 'all' || !decisions[i.id]))
const done = computed(() => Object.keys(decisions).length)

const currentId = ref<string>(typeof route.query.item === 'string' ? route.query.item : items[0].id)
const current = computed<ReviewItem | undefined>(() => items.find((i) => i.id === currentId.value))

/* Campos editáveis: começam com a sugestão do validador, quando existe. */
const edits = reactive<Record<string, string>>({})
watch(
  current,
  (it) => {
    for (const k of Object.keys(edits)) delete edits[k]
    it?.fields.forEach((f) => (edits[f.key] = f.extracted))
  },
  { immediate: true },
)
const changed = computed(() => !!current.value?.fields.some((f) => edits[f.key] !== f.extracted))

function applySuggestion(key: string, value: string) {
  edits[key] = value
}

const VERB: Record<Decision, string> = { approved: 'aprovado', corrected: 'corrigido e aprovado', rejected: 'rejeitado' }
function decide(d: Decision) {
  const it = current.value
  if (!it || it.demo) return
  if (d === 'corrected' && !changed.value) return
  decisions[it.id] = d
  push(`Valor ${VERB[d]}. ${items.length - done.value} pendentes.`, d === 'rejected' ? 'neutral' : 'ok')
  const next = items.find((i) => !decisions[i.id] && !i.demo)
  if (next) currentId.value = next.id
}

function onKey(e: KeyboardEvent) {
  const t = e.target as HTMLElement
  if (t.closest('input, textarea, select') || e.metaKey || e.ctrlKey) return
  if (e.key === 'a') decide('approved')
  if (e.key === 'c') decide('corrected')
  if (e.key === 'r') decide('rejected')
  if (e.key === 'j' || e.key === 'k') {
    const idx = list.value.findIndex((i) => i.id === currentId.value)
    const n = list.value[idx + (e.key === 'j' ? 1 : -1)]
    if (n) currentId.value = n.id
  }
}
onMounted(() => window.addEventListener('keydown', onKey))
onBeforeUnmount(() => window.removeEventListener('keydown', onKey))

const shortDoc = (it: ReviewItem) => {
  if (it.demo) return 'Demonstração'
  const d = docById(it.provenance.docId)
  return `${d.authors[0].split(' ').pop()}${d.authors.length > 1 ? ' et al.' : ''} (${d.year}), p. ${it.provenance.page}`
}
</script>

<template>
  <ViewHeader title="Revisão" subtitle="Valores que a validação automática não aprovou">
    <div class="progress" :aria-label="`${done} de ${items.length} revisados`">
      <div class="track"><span :style="{ width: `${(done / items.length) * 100}%` }" /></div>
      <span><strong>{{ done }}</strong> de {{ items.length }} revisados</span>
    </div>
  </ViewHeader>

  <div class="layout">
    <aside class="queue" aria-label="Fila de revisão">
      <div class="q-head">
        <SegmentedControl
          v-model="show"
          :options="[
            { value: 'pending', label: `Pendentes ${items.length - done}` },
            { value: 'all', label: 'Todos' },
          ]"
          label="Mostrar"
        />
      </div>
      <ul class="scroll">
        <li v-for="it in list" :key="it.id">
          <button class="q-item" :class="{ on: it.id === currentId, demo: it.demo }" @click="currentId = it.id">
            <span class="reason" :class="`r-${it.reason}`">{{ REVIEW_REASON_LABEL[it.reason] }}</span>
            <span class="q-title">{{ it.title }}</span>
            <span class="q-src">{{ shortDoc(it) }}</span>
            <span v-if="decisions[it.id]" class="q-done">{{ VERB[decisions[it.id]] }}</span>
          </button>
        </li>
      </ul>
      <EmptyState v-if="!list.length" icon="check" title="Fila vazia">
        Todos os valores sinalizados foram revisados. Novos itens aparecem depois da próxima extração.
      </EmptyState>
      <p class="kbd-help">
        <kbd>J</kbd> <kbd>K</kbd> navegam, <kbd>A</kbd> aprova, <kbd>C</kbd> corrige, <kbd>R</kbd> rejeita
      </p>
    </aside>

    <section v-if="current && !current.demo" class="detail scroll" aria-label="Item em revisão">
      <div class="d-head">
        <span class="reason" :class="`r-${current.reason}`">{{ REVIEW_REASON_LABEL[current.reason] }}</span>
        <h2>{{ current.title }}</h2>
        <p>{{ current.summary }}</p>
      </div>

      <div class="cols">
        <div class="panel">
          <h3>No documento</h3>
          <p class="where">
            {{ docById(current.provenance.docId).title }}
            <span class="muted">, p. {{ current.provenance.page }}</span>
          </p>
          <SourceSnippet :snippet="current.provenance.snippet" :highlight="current.provenance.highlight" dense />
          <p class="id chunk">{{ current.provenance.chunkId.split(':').pop() }}</p>
        </div>

        <div class="panel">
          <h3>Extraído</h3>
          <div class="fields">
            <label v-for="f in current.fields" :key="f.key" class="f-row" :class="{ edited: edits[f.key] !== f.extracted }">
              <span class="f-label">{{ f.label }}</span>
              <span class="f-input">
                <input v-model="edits[f.key]" />
                <span v-if="f.unit" class="unit">{{ f.unit }}</span>
              </span>
              <button v-if="f.suggestion && edits[f.key] !== f.suggestion" class="suggest" @click="applySuggestion(f.key, f.suggestion)">
                Usar {{ f.suggestion }}
              </button>
              <span v-else-if="edits[f.key] !== f.extracted" class="was">era {{ f.extracted }}</span>
            </label>
          </div>

          <h3 class="mt">Por que foi sinalizado</h3>
          <ul class="checks">
            <li v-for="c in current.checks" :key="c.id">
              <StatusBadge :status="c.status" compact :label="c.label" />
              <span><strong>{{ c.label }}.</strong> {{ c.detail }}</span>
            </li>
          </ul>
        </div>
      </div>

      <footer class="decide">
        <span v-if="decisions[current.id]" class="muted">Decisão registrada: {{ VERB[decisions[current.id]] }}.</span>
        <span v-else class="muted">{{ changed ? 'Você alterou campos: use Corrigir e aprovar.' : 'Nenhum campo alterado.' }}</span>
        <div class="btns">
          <BaseButton variant="danger" icon="x" kbd="R" @click="decide('rejected')">Rejeitar</BaseButton>
          <BaseButton icon="check" kbd="A" :disabled="changed" @click="decide('approved')">Aprovar como está</BaseButton>
          <BaseButton variant="primary" kbd="C" :disabled="!changed" @click="decide('corrected')">Corrigir e aprovar</BaseButton>
        </div>
      </footer>
    </section>

    <section v-else class="detail">
      <EmptyState icon="info" title="Item sintético de demonstração">
        Este item só existe para preencher a fila. Os quatro primeiros itens vêm de tabelas reais do corpus.
      </EmptyState>
    </section>
  </div>
</template>

<style scoped>
.progress {
  display: flex;
  align-items: center;
  gap: var(--space-12);
  font: var(--text-caption);
  color: var(--text-secondary);
  max-width: 360px;
}
.track {
  flex: 1;
  height: 6px;
  border-radius: 3px;
  background: var(--bg-sunken);
  box-shadow: inset 0 0 0 1px var(--border-default);
  overflow: hidden;
}
.track span {
  display: block;
  height: 100%;
  background: var(--status-ok);
  transition: width 200ms;
}
.layout {
  flex: 1;
  min-height: 0;
  display: grid;
  grid-template-columns: 340px minmax(0, 1fr);
}
.queue {
  display: flex;
  flex-direction: column;
  min-height: 0;
  background: var(--bg-surface);
  border-right: 1px solid var(--border-default);
}
.q-head {
  padding: var(--space-12) var(--space-16);
  border-bottom: 1px solid var(--border-subtle);
}
.queue ul {
  list-style: none;
  margin: 0;
  padding: var(--space-8);
  flex: 1;
  min-height: 0;
}
.q-item {
  width: 100%;
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: var(--space-4);
  padding: var(--space-12);
  border: 0;
  border-radius: var(--radius-sm);
  background: none;
  text-align: left;
}
.q-item:hover {
  background: var(--bg-hover);
}
.q-item.on {
  background: var(--bg-selected);
  box-shadow: inset 3px 0 0 var(--bg-accent);
}
.q-item.demo .q-title {
  color: var(--text-secondary);
}
.q-title {
  font: var(--text-ui-strong);
}
.q-src {
  font: var(--text-caption);
  color: var(--text-muted);
}
.q-done {
  font: var(--text-caption-strong);
  color: var(--status-ok);
}
.reason {
  font: var(--text-caption-strong);
  padding: 1px var(--space-6);
  border-radius: var(--radius-xs);
  background: var(--status-warn-weak);
  color: var(--status-warn);
}
.reason.r-unit {
  background: var(--status-error-weak);
  color: var(--status-error);
}
.reason.r-origin {
  background: var(--bg-sunken);
  color: var(--text-secondary);
  box-shadow: inset 0 0 0 1px var(--border-default);
}
.kbd-help {
  padding: var(--space-12) var(--space-16);
  border-top: 1px solid var(--border-subtle);
  font: var(--text-caption);
  color: var(--text-muted);
}
kbd {
  font: var(--text-micro);
  padding: 1px 5px;
  border: 1px solid var(--border-default);
  border-bottom-width: 2px;
  border-radius: var(--radius-xs);
  background: var(--bg-surface);
  color: var(--text-secondary);
}

.detail {
  min-height: 0;
  padding: var(--space-24);
  display: flex;
  flex-direction: column;
  gap: var(--space-20);
}
.d-head {
  max-width: 760px;
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: var(--space-6);
}
.d-head h2 {
  font: var(--text-display);
}
.d-head p {
  font: var(--text-body);
  color: var(--text-secondary);
}
.cols {
  display: grid;
  grid-template-columns: minmax(0, 1.2fr) minmax(320px, 1fr);
  gap: var(--space-16);
  align-items: start;
}
.panel {
  min-width: 0;
  padding: var(--space-16);
  background: var(--bg-surface);
  border: 1px solid var(--border-default);
  border-radius: var(--radius-md);
}
.panel h3 {
  font: var(--text-caption-strong);
  color: var(--text-secondary);
  margin-bottom: var(--space-8);
}
.panel h3.mt {
  margin-top: var(--space-20);
}
.where {
  font: var(--text-source-title);
  font-size: 14px;
  line-height: 20px;
  margin-bottom: var(--space-12);
}
.chunk {
  margin-top: var(--space-8);
}
.fields {
  display: flex;
  flex-direction: column;
  gap: var(--space-8);
}
.f-row {
  display: grid;
  grid-template-columns: 120px 1fr auto;
  align-items: center;
  gap: var(--space-8);
}
.f-label {
  color: var(--text-secondary);
}
.f-input {
  display: flex;
  align-items: center;
  height: 32px;
  padding: 0 var(--space-8);
  border: 1px solid var(--border-default);
  border-radius: var(--radius-sm);
  background: var(--bg-surface);
}
.f-input:focus-within {
  border-color: var(--border-focus);
  box-shadow: 0 0 0 2px var(--bg-accent-weak);
}
.edited .f-input {
  border-color: var(--bg-accent);
  background: var(--bg-selected);
}
.f-input input {
  flex: 1;
  min-width: 0;
  border: 0;
  background: none;
  outline: none;
  font: var(--text-ui-strong);
}
.unit {
  font: var(--text-caption);
  color: var(--text-muted);
}
.suggest {
  border: 0;
  background: none;
  padding: 0;
  font: var(--text-caption-strong);
  color: var(--text-accent);
  white-space: nowrap;
}
.was {
  font: var(--text-caption);
  color: var(--text-muted);
  white-space: nowrap;
}
.checks {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: var(--space-8);
  font: var(--text-caption);
  color: var(--text-secondary);
}
.checks li {
  display: flex;
  gap: var(--space-4);
}
.checks strong {
  color: var(--text-primary);
}
.decide {
  margin-top: auto;
  position: sticky;
  bottom: 0;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-16);
  padding: var(--space-12) var(--space-16);
  background: var(--bg-surface);
  border: 1px solid var(--border-default);
  border-radius: var(--radius-md);
  box-shadow: var(--shadow-float);
}
.btns {
  display: flex;
  gap: var(--space-8);
}
</style>
