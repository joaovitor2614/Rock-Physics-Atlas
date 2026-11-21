<script setup lang="ts">
import { computed } from 'vue'
import { RouterLink } from 'vue-router'
import type { SampleRecord } from '@/api/types'
import { docById } from '@/api/mock'
import { FLUID_LABEL, METHOD_LABEL, PROPERTIES, fmt, fmtProp, lithologyLabel, type PropKey } from '@/api/vocab'
import { useToast } from '@/composables/useToast'
import AppIcon from './AppIcon.vue'
import BaseButton from './BaseButton.vue'
import LithoSwatch from './LithoSwatch.vue'
import OriginMark from './OriginMark.vue'
import SourceSnippet from './SourceSnippet.vue'
import StatusBadge from './StatusBadge.vue'

const props = defineProps<{ record: SampleRecord }>()
const emit = defineEmits<{ close: []; report: [] }>()
const { push } = useToast()

const doc = computed(() => docById(props.record.provenance.docId))
const PROPS: PropKey[] = ['porosity', 'vp', 'vs', 'rho']

const vpvs = computed(() => (props.record.vp && props.record.vs ? props.record.vp / props.record.vs : null))
const ip = computed(() => (props.record.vp && props.record.rho ? props.record.vp * props.record.rho : null))

const citation = computed(() => {
  const d = doc.value
  return `${d.authors.join(', ')} (${d.year}). ${d.title}. ${d.venue}, p. ${props.record.provenance.page}.`
})

async function copy(text: string, what: string) {
  try {
    await navigator.clipboard.writeText(text)
    push(`${what} copiado`, 'ok')
  } catch {
    push(`Não foi possível copiar: o navegador bloqueou a área de transferência`, 'error')
  }
}
</script>

<template>
  <aside class="panel" aria-label="Origem do registro">
    <header class="head">
      <div class="title">
        <span class="kicker">
          <LithoSwatch :lithology="record.lithology" :size="12" />
          {{ lithologyLabel(record.lithology) }}<template v-if="record.field">, campo de {{ record.field }}</template>
        </span>
        <h2>{{ record.label }}</h2>
      </div>
      <BaseButton variant="ghost" size="sm" icon="x" label="Fechar painel" @click="emit('close')" />
    </header>

    <div class="body scroll">
      <div v-if="record.demo" class="demo-note">
        <AppIcon name="info" :size="14" />
        Registro sintético de demonstração. Ele não vem de nenhum artigo do corpus.
      </div>

      <section class="values" aria-label="Valores extraídos">
        <div v-for="k in PROPS" :key="k" class="value" :class="{ missing: record[k] === null }">
          <span class="sym">{{ PROPERTIES[k].symbol }}</span>
          <span class="v">{{ fmtProp(k, record[k]) }}</span>
          <span class="u">{{ record[k] === null ? 'não informado' : PROPERTIES[k].unit }}</span>
        </div>
      </section>

      <dl class="derived">
        <div>
          <dt>Vp/Vs <span class="calc">calculado</span></dt>
          <dd>{{ fmt(vpvs, 2) }}</dd>
        </div>
        <div>
          <dt>Ip = ρ·Vp <span class="calc">calculado</span></dt>
          <dd>{{ fmt(ip, 2) }} <span class="u">g/cm³·km/s</span></dd>
        </div>
      </dl>

      <section class="block">
        <h3>Condições</h3>
        <dl class="kv">
          <dt>Pressão efetiva</dt>
          <dd>{{ record.peff === null ? 'Não informada' : `${fmt(record.peff, 0)} MPa` }}</dd>
          <dt>Fluido</dt>
          <dd>{{ FLUID_LABEL[record.fluid] }}</dd>
          <dt>Método</dt>
          <dd>{{ METHOD_LABEL[record.method] }}</dd>
          <dt>Modelo</dt>
          <dd>{{ record.model ?? 'Nenhum' }}</dd>
        </dl>
      </section>

      <section class="block">
        <h3>Origem do valor</h3>
        <div class="origin-row">
          <OriginMark :origin="record.origin" :color="`var(--litho-${record.lithology})`" />
          <span class="muted">
            {{
              record.origin === 'measured'
                ? 'Determinado pelos autores neste trabalho.'
                : `Reproduzido de ${record.citedFrom ?? 'outro trabalho'}.`
            }}
          </span>
        </div>
      </section>

      <section class="block">
        <h3>Fonte</h3>
        <p class="src-title">{{ doc.title }}</p>
        <p class="src-meta">{{ doc.authors.join(', ') }}</p>
        <p class="src-meta">{{ doc.venue }}, {{ doc.year }}</p>
        <dl class="kv loc">
          <dt>Página</dt>
          <dd>{{ record.provenance.page }}</dd>
          <dt>Seção</dt>
          <dd>{{ record.provenance.section }}</dd>
          <dt>Chunk</dt>
          <dd class="chunk">
            <span class="id">{{ record.provenance.chunkId.split(':').pop() }}</span>
            <button class="copy" :title="record.provenance.chunkId" @click="copy(record.provenance.chunkId, 'chunk_id')">
              <AppIcon name="copy" :size="13" />
              <span class="sr-only">Copiar chunk_id</span>
            </button>
          </dd>
        </dl>
        <SourceSnippet v-if="!record.demo" class="snip" :snippet="record.provenance.snippet" :highlight="record.provenance.highlight" dense />
      </section>

      <section class="block">
        <h3>Validação</h3>
        <ul class="checks">
          <li v-for="c in record.checks" :key="c.id">
            <StatusBadge :status="c.status" compact :label="c.label" />
            <div>
              <strong>{{ c.label }}</strong>
              <p>{{ c.detail }}</p>
            </div>
          </li>
        </ul>
      </section>
    </div>

    <footer class="actions">
      <RouterLink
        v-if="!record.demo"
        class="link-btn"
        :to="{ name: 'source', params: { docId: record.provenance.docId }, query: { chunk: record.provenance.chunkId, record: record.id } }"
      >
        <AppIcon name="file" :size="16" />
        Abrir no documento
      </RouterLink>
      <BaseButton icon="copy" :disabled="record.demo" @click="copy(citation, 'Citação')">Copiar citação</BaseButton>
      <BaseButton variant="ghost" icon="flag" label="Reportar erro de extração" @click="emit('report')" />
    </footer>
  </aside>
</template>

<style scoped>
.panel {
  display: flex;
  flex-direction: column;
  min-height: 0;
  height: 100%;
  background: var(--bg-surface);
  border-left: 1px solid var(--border-default);
}
.head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: var(--space-8);
  padding: var(--space-16) var(--space-16) var(--space-12);
  border-bottom: 1px solid var(--border-subtle);
}
.kicker {
  display: inline-flex;
  align-items: center;
  gap: var(--space-6);
  font: var(--text-caption);
  color: var(--text-secondary);
}
h2 {
  margin-top: var(--space-4);
  font: var(--text-title);
}
.body {
  flex: 1;
  min-height: 0;
  padding: var(--space-16);
  display: flex;
  flex-direction: column;
  gap: var(--space-20);
}
.demo-note {
  display: flex;
  gap: var(--space-8);
  align-items: flex-start;
  padding: var(--space-8) var(--space-12);
  border-radius: var(--radius-sm);
  background: var(--bg-sunken);
  border: 1px dashed var(--border-strong);
  font: var(--text-caption);
  color: var(--text-secondary);
}
.values {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  border: 1px solid var(--border-default);
  border-radius: var(--radius-md);
}
.value {
  display: flex;
  flex-direction: column;
  padding: var(--space-8) var(--space-12) var(--space-12);
}
.value + .value {
  border-left: 1px solid var(--border-subtle);
}
.sym {
  font: var(--text-caption-strong);
  color: var(--text-secondary);
}
.v {
  font: var(--text-data-large);
  margin-top: var(--space-2);
}
.u {
  font: var(--text-caption);
  color: var(--text-muted);
}
.missing .v {
  color: var(--text-muted);
  font-weight: 400;
}
.derived {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: var(--space-12);
  margin: calc(var(--space-12) * -1) 0 0;
}
.derived dt {
  font: var(--text-caption);
  color: var(--text-secondary);
}
.calc {
  color: var(--text-muted);
  font-style: italic;
}
.derived dd {
  margin: var(--space-2) 0 0;
  font: var(--text-ui-strong);
}
.block h3 {
  font: var(--text-caption-strong);
  color: var(--text-secondary);
  margin-bottom: var(--space-8);
}
.kv {
  display: grid;
  grid-template-columns: 112px 1fr;
  gap: var(--space-6) var(--space-12);
  margin: 0;
}
.kv dt {
  color: var(--text-secondary);
}
.kv dd {
  margin: 0;
}
.origin-row {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
  font-weight: 600;
}
.origin-row .muted {
  font-weight: 400;
}
.src-title {
  font: var(--text-source-title);
}
.src-meta {
  margin-top: var(--space-2);
  color: var(--text-secondary);
}
.loc {
  margin-top: var(--space-12);
}
.chunk {
  display: flex;
  align-items: center;
  gap: var(--space-6);
}
.copy {
  border: 0;
  background: none;
  padding: 2px;
  color: var(--text-muted);
  border-radius: var(--radius-xs);
}
.copy:hover {
  color: var(--text-primary);
  background: var(--bg-hover);
}
.snip {
  margin-top: var(--space-12);
}
.checks {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: var(--space-10, 10px);
}
.checks li {
  display: flex;
  gap: var(--space-6);
  align-items: flex-start;
}
.checks strong {
  font: var(--text-ui-strong);
}
.checks p {
  font: var(--text-caption);
  color: var(--text-secondary);
}
.actions {
  display: flex;
  gap: var(--space-8);
  padding: var(--space-12) var(--space-16);
  border-top: 1px solid var(--border-subtle);
}
.link-btn {
  display: inline-flex;
  align-items: center;
  gap: var(--space-6);
  height: 32px;
  padding: 0 var(--space-12);
  border-radius: var(--radius-sm);
  background: var(--bg-accent);
  color: var(--text-inverse);
  font: var(--text-ui-strong);
  white-space: nowrap;
}
.link-btn:hover {
  background: var(--bg-accent-hover);
  text-decoration: none;
}
</style>
