<script setup lang="ts">
import { computed } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import { DOCUMENTS, REAL_RECORDS, REVIEW_ITEMS } from '@/api/mock'
import type { Provenance, ValidationStatus } from '@/api/types'
import { PROPERTIES, fmtProp, lithologyLabel, type PropKey } from '@/api/vocab'
import { useToast } from '@/composables/useToast'
import AppIcon from '@/components/AppIcon.vue'
import BaseButton from '@/components/BaseButton.vue'
import EmptyState from '@/components/EmptyState.vue'
import LithoSwatch from '@/components/LithoSwatch.vue'
import OriginMark from '@/components/OriginMark.vue'
import SourceSnippet from '@/components/SourceSnippet.vue'
import StatusBadge from '@/components/StatusBadge.vue'

const route = useRoute()
const router = useRouter()
const { push } = useToast()

const doc = computed(() => DOCUMENTS.find((d) => d.docId === route.params.docId))

/** Tabelas detectadas pelo chunk.py (legendas reais de data/parsed). */
const OUTLINE: Record<string, { chunk: string; page: number; caption: string }[]> = {
  '371-DISSERT-Mario-Florencio-2021': [
    { chunk: 't1', page: 45, caption: 'Tabela 1: Propriedades da matriz sólida dos principais grupos petrofísicos' },
    { chunk: 't2', page: 49, caption: 'Tabela 2: Valores extraídos da literatura para o cálculo de Vsh' },
    { chunk: 't3', page: 54, caption: 'Tabela 3: Valores recomendados na utilização da equação de Archie' },
    { chunk: 't4', page: 62, caption: 'Tabela 4: Coeficientes da relação de Gardner' },
    { chunk: 't5', page: 64, caption: 'Tabela 5: Coeficientes da regressão Vs × Vp para litologias puras' },
    { chunk: 't6', page: 70, caption: 'Tabela 6: Propriedades elásticas dos minerais mais comuns' },
    { chunk: 't10', page: 120, caption: 'Tabela 8: Parâmetros elásticos dos fluidos' },
    { chunk: 't11', page: 126, caption: 'Tabela 9: Valores médios das propriedades petrofísicas por intervalo' },
    { chunk: 't12', page: 136, caption: 'Tabela 10: Constantes de Gardner para as litologias do campo' },
    { chunk: 't14', page: 159, caption: 'Tabela 16: Estatísticas entre perfis Vp, Vs e RhoB originais e estimados' },
    { chunk: 't15', page: 163, caption: 'Tabela 17: Estatísticas entre perfis PHIT, Vp, Vs e RhoB' },
  ],
  'Multiple response nonlinear regression applied to simultaneous density, vp and vs rock physics calibration and related statistical analysis ':
    [
      { chunk: 't1', page: 3, caption: 'Table 1: Parameters of the rock physics model' },
      { chunk: 't3', page: 4, caption: 'Table 2: Comparison of the two reservoirs' },
    ],
}

const outline = computed(() => (doc.value ? (OUTLINE[doc.value.docId] ?? []) : []))

type Entry = { prov: Provenance; status: ValidationStatus; count: number }
/** Situação de cada chunk: pior status entre registros e itens de revisão que vêm dele. */
const chunkInfo = computed(() => {
  const m = new Map<string, Entry>()
  const rank = { error: 0, warn: 1, pending: 2, ok: 3 } as const
  const add = (prov: Provenance, status: ValidationStatus, n: number) => {
    const cur = m.get(prov.chunkId)
    if (!cur) m.set(prov.chunkId, { prov, status, count: n })
    else {
      cur.count += n
      if (rank[status] < rank[cur.status]) cur.status = status
    }
  }
  for (const r of REAL_RECORDS) add(r.provenance, r.status, PROPS.filter((k) => r[k] !== null).length)
  for (const it of REVIEW_ITEMS.filter((i) => !i.demo)) {
    const worst = it.checks.find((c) => c.status === 'error') ? 'error' : 'warn'
    add(it.provenance, worst, it.fields.length)
  }
  return m
})

const PROPS: PropKey[] = ['porosity', 'vp', 'vs', 'rho']

const activeChunk = computed(() => {
  const q = route.query.chunk
  if (typeof q === 'string') return q
  const first = outline.value.find((o) => chunkInfo.value.has(`${doc.value?.docId}:${o.chunk}`))
  return first ? `${doc.value?.docId}:${first.chunk}` : null
})
const activeEntry = computed(() => (activeChunk.value ? chunkInfo.value.get(activeChunk.value) : undefined))
const activeOutline = computed(() => outline.value.find((o) => `${doc.value?.docId}:${o.chunk}` === activeChunk.value))

const recordsHere = computed(() => REAL_RECORDS.filter((r) => r.provenance.chunkId === activeChunk.value))
const reviewHere = computed(() => REVIEW_ITEMS.filter((i) => i.provenance.chunkId === activeChunk.value))

function openChunk(chunk: string) {
  router.replace({ query: { chunk: `${doc.value!.docId}:${chunk}` } })
}
</script>

<template>
  <header class="sh">
    <RouterLink to="/" class="back"><AppIcon name="chevron-left" :size="16" />Explorar</RouterLink>
    <div v-if="doc" class="doc-title">
      <h1>{{ doc.title }}</h1>
      <p>{{ doc.authors.join(', ') }}. {{ doc.venue }}, {{ doc.year }}. {{ doc.pages }} páginas.</p>
    </div>
    <div class="right">
      <BaseButton icon="external" :disabled="!doc" @click="push('O PDF original será servido pelo backend em /api/documents/…/pdf', 'neutral')">
        Abrir PDF
      </BaseButton>
    </div>
  </header>

  <div v-if="!doc" class="missing">
    <EmptyState icon="alert" tone="error" title="Documento não encontrado no corpus">
      O identificador “{{ route.params.docId }}” não corresponde a nenhum PDF em source/articles. O arquivo pode ter sido
      renomeado ou removido desde a última ingestão.
      <template #actions>
        <RouterLink to="/corpus" class="btn-link">Ver documentos do corpus</RouterLink>
      </template>
    </EmptyState>
  </div>

  <div v-else class="layout">
    <!-- SUMÁRIO -->
    <nav class="outline scroll" aria-label="Tabelas do documento">
      <h2>Tabelas detectadas</h2>
      <p class="muted small">{{ doc.chunks.table }} chunks de tabela, {{ doc.chunks.text }} de texto</p>
      <ul v-if="outline.length">
        <li v-for="o in outline" :key="o.chunk">
          <button
            class="o-item"
            :class="{ on: `${doc.docId}:${o.chunk}` === activeChunk }"
            :aria-current="`${doc.docId}:${o.chunk}` === activeChunk ? 'true' : undefined"
            @click="openChunk(o.chunk)"
          >
            <span class="o-page">p. {{ o.page }}</span>
            <span class="o-cap">{{ o.caption }}</span>
            <StatusBadge
              v-if="chunkInfo.get(`${doc.docId}:${o.chunk}`)"
              :status="chunkInfo.get(`${doc.docId}:${o.chunk}`)!.status"
              compact
            />
            <span v-else class="o-none" title="Nenhum valor extraído">—</span>
          </button>
        </li>
      </ul>
      <p v-else class="muted small pad">A extração ainda não rodou para este documento.</p>
    </nav>

    <!-- PÁGINA -->
    <section class="page-col scroll" aria-label="Trecho no documento">
      <article v-if="activeEntry" class="sheet">
        <div class="sheet-meta">
          <span>Página {{ activeEntry.prov.page }} de {{ doc.pages }}</span>
          <span class="id">{{ activeEntry.prov.chunkId.split(':').pop() }}</span>
        </div>
        <p class="sheet-section">{{ activeEntry.prov.section }}</p>
        <SourceSnippet :snippet="activeEntry.prov.snippet" :highlight="activeEntry.prov.highlight" />
        <p class="sheet-foot">
          Texto do chunk como está em data/parsed. As células marcadas são as que geraram valores.
        </p>
      </article>
      <article v-else class="sheet">
        <EmptyState icon="table" :title="activeOutline ? 'Nenhum valor extraído desta tabela' : 'Escolha uma tabela'">
          {{
            activeOutline
              ? 'A tabela foi lida, mas nenhuma coluna corresponde a Vp, Vs, densidade ou porosidade.'
              : 'Selecione uma tabela no sumário para ver o trecho e os valores extraídos.'
          }}
        </EmptyState>
      </article>
    </section>

    <!-- VALORES -->
    <aside class="values scroll" aria-label="Valores extraídos deste trecho">
      <h2>Valores extraídos</h2>

      <div v-for="r in recordsHere" :key="r.id" class="rec">
        <div class="rec-head">
          <strong>{{ r.label }}</strong>
          <StatusBadge :status="r.status" />
        </div>
        <div class="rec-sub">
          <LithoSwatch :lithology="r.lithology" :size="12" />{{ lithologyLabel(r.lithology) }}
          <OriginMark :origin="r.origin" :color="`var(--litho-${r.lithology})`" />
        </div>
        <table class="fields">
          <thead>
            <tr>
              <th>Propriedade</th>
              <th class="num">Valor</th>
              <th>Unidade</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="k in PROPS.filter((k) => r[k] !== null)" :key="k">
              <td>{{ PROPERTIES[k].name }} <span class="muted">{{ PROPERTIES[k].symbol }}</span></td>
              <td class="num">{{ fmtProp(k, r[k]) }}</td>
              <td class="muted">{{ PROPERTIES[k].unit }}</td>
            </tr>
          </tbody>
        </table>
        <ul class="checks">
          <li v-for="c in r.checks" :key="c.id">
            <StatusBadge :status="c.status" compact :label="c.label" />
            <span><strong>{{ c.label }}.</strong> {{ c.detail }}</span>
          </li>
        </ul>
      </div>

      <div v-for="it in reviewHere" :key="it.id" class="rec flagged">
        <div class="rec-head">
          <strong>{{ it.title }}</strong>
        </div>
        <p class="muted small">{{ it.summary }}</p>
        <RouterLink :to="{ name: 'review', query: { item: it.id } }" class="btn-link small-btn">Revisar este valor</RouterLink>
      </div>

      <EmptyState
        v-if="!recordsHere.length && !reviewHere.length"
        icon="info"
        title="Nada extraído deste trecho"
      >
        {{
          doc.scope === 'carbonate'
            ? 'Este documento trata de carbonatos, que estão fora do escopo do MVP.'
            : 'Quando a extração rodar, os valores aparecem aqui com a célula de origem.'
        }}
      </EmptyState>
    </aside>
  </div>
</template>

<style scoped>
.sh {
  flex: none;
  display: flex;
  align-items: center;
  gap: var(--space-20);
  min-height: 60px;
  padding: var(--space-8) var(--space-20);
  background: var(--bg-surface);
  border-bottom: 1px solid var(--border-default);
}
.back {
  display: inline-flex;
  align-items: center;
  gap: var(--space-4);
  font: var(--text-ui-strong);
  flex: none;
}
.doc-title {
  min-width: 0;
}
.doc-title h1 {
  font: var(--text-source-title);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.doc-title p {
  font: var(--text-caption);
  color: var(--text-secondary);
  margin-top: var(--space-2);
}
.right {
  margin-left: auto;
}
.missing {
  padding: var(--space-32);
}
.btn-link {
  display: inline-flex;
  align-items: center;
  height: 32px;
  padding: 0 var(--space-12);
  border: 1px solid var(--border-default);
  border-radius: var(--radius-sm);
  background: var(--bg-surface);
  color: var(--text-primary);
  font: var(--text-ui-strong);
}
.btn-link:hover {
  text-decoration: none;
  border-color: var(--border-strong);
}
.small-btn {
  height: 26px;
  margin-top: var(--space-8);
  font: var(--text-caption-strong);
}

.layout {
  flex: 1;
  min-height: 0;
  display: grid;
  grid-template-columns: 280px minmax(0, 1fr) 380px;
}
.outline {
  background: var(--bg-surface);
  border-right: 1px solid var(--border-default);
  padding: var(--space-16) var(--space-8);
}
.outline h2,
.values h2 {
  font: var(--text-heading);
  padding: 0 var(--space-8);
}
.small {
  font: var(--text-caption);
  padding: var(--space-2) var(--space-8) 0;
}
.pad {
  padding-top: var(--space-12);
}
.outline ul {
  list-style: none;
  margin: var(--space-12) 0 0;
  padding: 0;
}
.o-item {
  width: 100%;
  display: grid;
  grid-template-columns: 44px 1fr 22px;
  gap: var(--space-8);
  align-items: start;
  padding: var(--space-8);
  border: 0;
  border-radius: var(--radius-sm);
  background: none;
  text-align: left;
}
.o-item:hover {
  background: var(--bg-hover);
}
.o-item.on {
  background: var(--bg-selected);
  box-shadow: inset 3px 0 0 var(--bg-accent);
}
.o-page {
  font: var(--text-caption-strong);
  color: var(--text-secondary);
  padding-top: 1px;
}
.o-cap {
  font: var(--text-caption);
  color: var(--text-primary);
}
.o-none {
  text-align: center;
  color: var(--text-muted);
}

.page-col {
  padding: var(--space-24);
}
.sheet {
  max-width: 760px;
  margin: 0 auto;
  padding: var(--space-32) 40px;
  background: var(--bg-surface);
  border: 1px solid var(--border-default);
  border-radius: var(--radius-xs);
  box-shadow: 0 1px 2px rgb(23 36 43 / 0.05);
}
.sheet-meta {
  display: flex;
  justify-content: space-between;
  font: var(--text-caption);
  color: var(--text-muted);
  padding-bottom: var(--space-12);
  margin-bottom: var(--space-20);
  border-bottom: 1px solid var(--border-subtle);
}
.sheet-section {
  font: 600 13px/18px var(--font-source);
  color: var(--text-secondary);
  margin-bottom: var(--space-12);
}
.sheet-foot {
  margin-top: var(--space-20);
  font: var(--text-caption);
  color: var(--text-muted);
}

.values {
  background: var(--bg-surface);
  border-left: 1px solid var(--border-default);
  padding: var(--space-16) var(--space-8);
  display: flex;
  flex-direction: column;
  gap: var(--space-12);
}
.rec {
  margin: 0 var(--space-8);
  padding: var(--space-12);
  border: 1px solid var(--border-default);
  border-radius: var(--radius-md);
}
.rec.flagged {
  border-color: #e7cf9f;
  background: #fffbf2;
}
.rec-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: var(--space-8);
}
.rec-sub {
  display: flex;
  align-items: center;
  gap: var(--space-6);
  margin-top: var(--space-4);
  font: var(--text-caption);
  color: var(--text-secondary);
}
.rec-sub :deep(.origin) {
  margin-left: var(--space-8);
}
.fields {
  width: 100%;
  border-collapse: collapse;
  margin-top: var(--space-12);
}
.fields th {
  font: var(--text-caption-strong);
  color: var(--text-secondary);
  text-align: left;
  padding: 0 0 var(--space-4);
  border-bottom: 1px solid var(--border-default);
}
.fields td {
  padding: var(--space-6) 0;
  border-bottom: 1px solid var(--border-subtle);
}
.fields .num {
  text-align: right;
  padding-right: var(--space-12);
  font-weight: 600;
}
.checks {
  list-style: none;
  margin: var(--space-12) 0 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: var(--space-6);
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
</style>
