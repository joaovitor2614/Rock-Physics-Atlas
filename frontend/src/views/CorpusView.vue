<script setup lang="ts">
import { computed, ref } from 'vue'
import { RouterLink } from 'vue-router'
import { DOCUMENTS } from '@/api/mock'
import type { PipelineStage, SourceDoc, StageState } from '@/api/types'
import { useToast } from '@/composables/useToast'
import AppIcon from '@/components/AppIcon.vue'
import BaseButton from '@/components/BaseButton.vue'
import BaseDialog from '@/components/BaseDialog.vue'
import CheckRow from '@/components/CheckRow.vue'
import ViewHeader from '@/components/ViewHeader.vue'

const { push } = useToast()
const docs = DOCUMENTS

const totals = computed(() => ({
  docs: docs.length,
  pages: docs.reduce((s, d) => s + d.pages, 0),
  text: docs.reduce((s, d) => s + d.chunks.text, 0),
  table: docs.reduce((s, d) => s + d.chunks.table, 0),
  values: docs.reduce((s, d) => s + d.values, 0),
  outOfScope: docs.filter((d) => d.scope === 'carbonate').length,
}))

const STAGES: { key: PipelineStage; label: string; file: string }[] = [
  { key: 'parse', label: 'Parsing', file: 'parse.py' },
  { key: 'chunk', label: 'Chunks', file: 'chunk.py' },
  { key: 'embed', label: 'Embeddings', file: 'embed.py' },
  { key: 'extract', label: 'Extração', file: 'extraction/' },
  { key: 'validate', label: 'Validação', file: 'validation/' },
]
const STATE_LABEL: Record<StageState, string> = {
  done: 'concluído',
  cached: 'em cache',
  running: 'em andamento',
  queued: 'na fila',
  skipped: 'pulado',
  failed: 'falhou',
}

const maxChunks = Math.max(...docs.map((d) => d.chunks.text + d.chunks.table))

/* Saída no mesmo formato que scripts/ingest.py imprime. */
const LOG = computed(() =>
  docs.map((d) => {
    const name = d.sourceFile.length > 60 ? d.sourceFile.slice(0, 60) : d.sourceFile.padEnd(60)
    const kinds = d.chunks.table ? `{'text': ${d.chunks.text}, 'table': ${d.chunks.table}}` : `{'text': ${d.chunks.text}}`
    return `${name} páginas=${String(d.pages).padStart(3)} chunks=${String(d.chunks.text + d.chunks.table).padStart(4)} ${kinds} emb=cache`
  }),
)

const runOpen = ref(false)
const noEmbed = ref(false)
const forceEmbed = ref(false)
const command = computed(
  () => `uv run python scripts/ingest.py${noEmbed.value ? ' --no-embed' : ''}${forceEmbed.value && !noEmbed.value ? ' --force-embed' : ''}`,
)
function run() {
  runOpen.value = false
  push('Ingestão iniciada. Documentos sem mudança usam o cache de embeddings.', 'ok')
}

const firstAuthor = (d: SourceDoc) => `${d.authors[0]}${d.authors.length > 1 ? ' et al.' : ''}`
</script>

<template>
  <ViewHeader title="Corpus" subtitle="PDFs em source/articles e o estado de cada etapa do pipeline">
    <dl class="stats">
      <div><dt>Documentos</dt><dd>{{ totals.docs }}</dd></div>
      <div><dt>Páginas</dt><dd>{{ totals.pages }}</dd></div>
      <div><dt>Chunks de texto</dt><dd>{{ totals.text }}</dd></div>
      <div><dt>Chunks de tabela</dt><dd>{{ totals.table }}</dd></div>
      <div><dt>Valores extraídos</dt><dd>{{ totals.values }}</dd></div>
    </dl>
    <template #actions>
      <BaseButton variant="primary" icon="play" @click="runOpen = true">Rodar ingestão</BaseButton>
    </template>
  </ViewHeader>

  <div class="body scroll">
    <div class="notice">
      <AppIcon name="alert" :size="16" />
      <p>
        <strong>Licenças a confirmar.</strong> O README pede conteúdo com licença que permita processamento, como CC BY 4.0.
        Os sete PDFs atuais são da SBGf, cujo aviso proíbe reprodução para fins comerciais.
      </p>
    </div>

    <div class="card">
      <table class="docs">
        <thead>
          <tr>
            <th>Documento</th>
            <th class="num">Ano</th>
            <th class="num">Páginas</th>
            <th>Chunks</th>
            <th>Pipeline</th>
            <th class="num">Valores</th>
            <th>Escopo</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="d in docs" :key="d.docId" :class="{ out: d.scope === 'carbonate' }">
            <td class="doc">
              <RouterLink :to="{ name: 'source', params: { docId: d.docId } }" class="d-title">{{ d.title }}</RouterLink>
              <span class="d-meta">{{ firstAuthor(d) }}{{ firstAuthor(d).endsWith('.') ? '' : '.' }} {{ d.venue }}</span>
            </td>
            <td class="num">{{ d.year }}</td>
            <td class="num">{{ d.pages }}</td>
            <td>
              <div class="chunks" :title="`${d.chunks.text} de texto, ${d.chunks.table} de tabela`">
                <span class="bar">
                  <span class="t" :style="{ width: `${(d.chunks.text / maxChunks) * 100}%` }" />
                  <span class="tb" :style="{ width: `${Math.max(d.chunks.table ? 1.5 : 0, (d.chunks.table / maxChunks) * 100)}%` }" />
                </span>
                <span class="c-num">{{ d.chunks.text }} + {{ d.chunks.table }}</span>
              </div>
            </td>
            <td>
              <ol class="stages" :aria-label="`Pipeline de ${d.title}`">
                <li
                  v-for="s in STAGES"
                  :key="s.key"
                  :class="`st-${d.stages[s.key]}`"
                  :title="`${s.label} (${s.file}): ${STATE_LABEL[d.stages[s.key]]}`"
                >
                  <span class="pip" aria-hidden="true">
                    <AppIcon v-if="d.stages[s.key] === 'done' || d.stages[s.key] === 'cached'" name="check" :size="10" />
                    <AppIcon v-else-if="d.stages[s.key] === 'failed'" name="x" :size="10" />
                  </span>
                  <span class="sr-only">{{ s.label }}: {{ STATE_LABEL[d.stages[s.key]] }}</span>
                </li>
              </ol>
              <span class="stage-note">
                <template v-if="d.stages.extract === 'failed'">Extração falhou: resposta do LLM fora do schema</template>
                <template v-else-if="d.stages.validate === 'running'">Validando valores</template>
                <template v-else-if="d.stages.extract === 'queued'">Extração na fila</template>
                <template v-else-if="d.scope === 'carbonate'">Extração pulada</template>
                <template v-else>Concluído</template>
              </span>
            </td>
            <td class="num">{{ d.values || '—' }}</td>
            <td>
              <span class="scope" :class="d.scope">{{ d.scope === 'carbonate' ? 'Carbonato, fora do MVP' : 'Siliciclástico' }}</span>
            </td>
          </tr>
        </tbody>
      </table>
      <div class="legend">
        <span v-for="s in STAGES" :key="s.key">{{ s.label }} <span class="id">{{ s.file }}</span></span>
      </div>
    </div>

    <div class="card log">
      <div class="log-head">
        <h2>Última ingestão</h2>
        <span class="muted">19 nov. 2026, 18:41, 7 PDFs, todos com embeddings em cache</span>
      </div>
      <pre class="scroll"><code><span class="cmd">$ uv run python scripts/ingest.py</span>
<template v-for="l in LOG" :key="l">{{ l }}
</template></code></pre>
    </div>
  </div>

  <BaseDialog
    :open="runOpen"
    title="Rodar ingestão"
    description="Parsing, chunking e embeddings para todos os PDFs de source/articles."
    @close="runOpen = false"
  >
    <div class="opts">
      <CheckRow label="Pular embeddings (só parsing e chunking)" :checked="noEmbed" @toggle="noEmbed = !noEmbed" />
      <CheckRow
        label="Recalcular embeddings mesmo sem mudanças"
        :checked="forceEmbed"
        :disabled="noEmbed"
        @toggle="forceEmbed = !forceEmbed"
      />
    </div>
    <p class="hint">
      Sem a segunda opção, documentos cujo chunking não mudou são reaproveitados pelo fingerprint e não recarregam o bge-m3.
    </p>
    <pre class="cmd-preview"><code>{{ command }}</code></pre>
    <template #footer>
      <BaseButton variant="ghost" @click="runOpen = false">Cancelar</BaseButton>
      <BaseButton variant="primary" icon="play" @click="run">Rodar ingestão</BaseButton>
    </template>
  </BaseDialog>
</template>

<style scoped>
.stats {
  display: flex;
  gap: var(--space-24);
  margin: 0;
}
.stats div {
  display: flex;
  flex-direction: column;
}
.stats dt {
  font: var(--text-caption);
  color: var(--text-secondary);
}
.stats dd {
  margin: 0;
  font: var(--text-heading);
}
.body {
  flex: 1;
  min-height: 0;
  padding: var(--space-16) var(--space-20) var(--space-24);
  display: flex;
  flex-direction: column;
  gap: var(--space-16);
}
.notice {
  display: flex;
  gap: var(--space-8);
  align-items: flex-start;
  padding: var(--space-12) var(--space-16);
  background: var(--status-warn-weak);
  color: var(--status-warn);
  border: 1px solid #ead6ab;
  border-radius: var(--radius-md);
}
.notice p {
  color: var(--text-primary);
}
.card {
  background: var(--bg-surface);
  border: 1px solid var(--border-default);
  border-radius: var(--radius-md);
}
.docs {
  width: 100%;
  border-collapse: collapse;
}
.docs th {
  text-align: left;
  font: var(--text-caption-strong);
  color: var(--text-secondary);
  padding: var(--space-8) var(--space-12);
  border-bottom: 1px solid var(--border-default);
  background: var(--bg-sunken);
}
.docs th:first-child {
  border-top-left-radius: var(--radius-md);
}
.docs th:last-child {
  border-top-right-radius: var(--radius-md);
}
.docs td {
  padding: var(--space-12);
  border-bottom: 1px solid var(--border-subtle);
  vertical-align: middle;
}
.docs .num {
  text-align: right;
}
.doc {
  max-width: 460px;
}
.d-title {
  display: block;
  font: var(--text-source-title);
  font-size: 15px;
  line-height: 20px;
  color: var(--text-primary);
}
.d-meta {
  display: block;
  margin-top: var(--space-2);
  font: var(--text-caption);
  color: var(--text-secondary);
}
tr.out .d-title {
  color: var(--text-secondary);
}
.chunks {
  display: flex;
  align-items: center;
  gap: var(--space-8);
  min-width: 170px;
}
.bar {
  display: flex;
  width: 96px;
  height: 8px;
  border-radius: 2px;
  background: var(--bg-sunken);
  overflow: hidden;
  gap: 1px;
}
.bar .t {
  background: #9bb9c6;
}
.bar .tb {
  background: var(--litho-sandstone);
}
.c-num {
  font: var(--text-caption);
  color: var(--text-secondary);
  white-space: nowrap;
}
.stages {
  list-style: none;
  display: flex;
  align-items: center;
  margin: 0;
  padding: 0;
}
.stages li {
  display: flex;
  align-items: center;
}
.stages li + li::before {
  content: '';
  width: 10px;
  height: 2px;
  background: var(--border-default);
}
.pip {
  width: 18px;
  height: 18px;
  display: grid;
  place-items: center;
  border-radius: 50%;
  border: 1.5px solid var(--border-strong);
  background: var(--bg-surface);
  color: var(--text-inverse);
}
.st-done .pip,
.st-cached .pip {
  background: var(--status-ok);
  border-color: var(--status-ok);
}
.st-running .pip {
  border-color: var(--bg-accent);
  background: conic-gradient(var(--bg-accent) 0 60%, var(--bg-surface) 60%);
}
.st-failed .pip {
  background: var(--status-error);
  border-color: var(--status-error);
}
.st-skipped .pip {
  border-style: dashed;
  background: var(--bg-sunken);
}
.stage-note {
  display: block;
  margin-top: var(--space-4);
  font: var(--text-caption);
  color: var(--text-secondary);
}
.scope {
  font: var(--text-caption);
  white-space: nowrap;
}
.scope.carbonate {
  color: var(--text-muted);
}
.legend {
  display: flex;
  gap: var(--space-20);
  padding: var(--space-8) var(--space-12);
  font: var(--text-caption);
  color: var(--text-secondary);
}
.log-head {
  display: flex;
  align-items: baseline;
  gap: var(--space-12);
  padding: var(--space-12) var(--space-16);
  border-bottom: 1px solid var(--border-subtle);
  font: var(--text-caption);
}
.log-head h2 {
  font: var(--text-heading);
}
pre {
  margin: 0;
  padding: var(--space-12) var(--space-16);
  font: var(--text-id);
  line-height: 20px;
  color: var(--text-secondary);
  background: var(--bg-sunken);
  border-radius: 0 0 var(--radius-md) var(--radius-md);
}
.cmd {
  color: var(--text-primary);
  font-weight: 500;
}
.opts {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
}
.hint {
  margin-top: var(--space-12);
  font: var(--text-caption);
  color: var(--text-secondary);
}
.cmd-preview {
  margin-top: var(--space-12);
  padding: var(--space-8) var(--space-12);
  border-radius: var(--radius-sm);
  background: var(--bg-inverse);
  color: #dfe8ec;
}
</style>
