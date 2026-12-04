<script setup lang="ts">
/** Barra direita: artigos com hits na última resposta, com os trechos sob demanda. */
import { computed, ref, watch } from 'vue'
import type { Article } from '@/types/article'
import type { AnswerStatus } from '@/types/chat'
import AppIcon from './AppIcon.vue'
import SourceSnippet from './SourceSnippet.vue'

const props = defineProps<{ articles: Article[]; answerId?: number; answerStatus?: AnswerStatus }>()

/** As citações só são conhecidas quando a resposta termina; até lá, não há "não citado". */
const verdict = computed(() => {
  if (props.answerStatus === 'done') return 'não citado na resposta'
  if (props.answerStatus === 'generating') return 'aguardando a resposta'
  return 'citações não conferidas'
})

const open = ref<Set<string>>(new Set())
// Uma resposta nova começa com tudo fechado. O fim da mesma resposta reordena
// os artigos, mas mantém abertos os trechos que o usuário estava lendo.
watch(
  () => props.answerId,
  () => (open.value = new Set()),
)

function toggle(docId: string) {
  const next = new Set(open.value)
  if (next.has(docId)) next.delete(docId)
  else next.add(docId)
  open.value = next
}

const plural = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`
</script>

<template>
  <aside class="panel" aria-label="Artigos encontrados">
    <h2>Artigos <span v-if="articles.length" class="count">({{ articles.length }})</span></h2>

    <p v-if="answerStatus === 'searching'" class="empty" role="status">Buscando artigos…</p>
    <p v-else-if="!articles.length" class="empty">Os artigos com trechos recuperados para a pergunta aparecem aqui.</p>

    <ul v-else class="list">
      <li
        v-for="a in articles"
        :key="a.docId"
        class="article"
        :class="{ uncited: answerStatus === 'done' && !a.cited.length }"
      >
        <div class="name" :title="a.name"><AppIcon name="file" :size="14" />{{ a.name }}</div>
        <div class="info">
          <span v-if="a.pages.length">pág. {{ a.pages.join(', ') }}</span>
          <span>{{ plural(a.hits.length, 'trecho', 'trechos') }}</span>
        </div>
        <div class="info">
          <template v-if="a.cited.length">
            citado <span v-for="n in a.cited" :key="n" class="cite">[{{ n }}]</span>
          </template>
          <template v-else>{{ verdict }}</template>
        </div>
        <button
          type="button"
          class="toggle"
          :aria-expanded="open.has(a.docId)"
          @click="toggle(a.docId)"
        >
          <AppIcon :name="open.has(a.docId) ? 'chevron-down' : 'chevron-right'" :size="14" />
          {{ open.has(a.docId) ? 'ocultar trechos' : 'ver trechos' }}
        </button>
        <div v-if="open.has(a.docId)" class="hits">
          <section v-for="h in a.hits" :key="h.chunk_id" class="hit">
            <header>
              <span class="cite">[{{ h.rank }}]</span>
              <span v-if="h.page !== null">p. {{ h.page }}</span>
              <span v-if="h.section">· {{ h.section }}</span>
            </header>
            <SourceSnippet :snippet="h.text" :highlight="[]" dense />
          </section>
        </div>
      </li>
    </ul>
  </aside>
</template>

<style scoped>
.panel {
  width: var(--inspector-width);
  flex-shrink: 0;
  height: 100%;
  overflow-y: auto;
  background: var(--bg-surface);
  border-left: 1px solid var(--border-default);
  padding: var(--space-16);
}
h2 {
  font: var(--text-heading);
  margin-bottom: var(--space-12);
}
.count {
  color: var(--text-muted);
  font-weight: 400;
}
.empty {
  font: var(--text-ui);
  color: var(--text-muted);
}
.list {
  list-style: none;
  margin: 0;
  padding: 0;
}
.article {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
  padding: var(--space-12) 0;
  border-top: 1px solid var(--border-subtle);
}
.uncited .name {
  color: var(--text-secondary);
  font-weight: 400;
}
.name {
  display: flex;
  align-items: center;
  gap: var(--space-6);
  font: var(--text-ui-strong);
  overflow: hidden;
  white-space: nowrap;
  text-overflow: ellipsis;
}
.info {
  display: flex;
  gap: var(--space-8);
  align-items: center;
  font: var(--text-caption);
  color: var(--text-muted);
  padding-left: 20px;
}
.cite {
  font: var(--text-caption-strong);
  color: var(--text-accent);
}
.toggle {
  align-self: flex-start;
  display: flex;
  align-items: center;
  gap: var(--space-4);
  margin-left: 16px;
  border: 0;
  background: transparent;
  color: var(--text-accent);
  font: var(--text-caption-strong);
  padding: var(--space-2) var(--space-4);
  border-radius: var(--radius-sm);
}
.toggle:hover {
  background: var(--bg-hover);
}
.hits {
  display: flex;
  flex-direction: column;
  gap: var(--space-12);
  padding: var(--space-8) 0 0 20px;
}
.hit header {
  display: flex;
  gap: var(--space-4);
  font: var(--text-caption);
  color: var(--text-secondary);
  margin-bottom: var(--space-4);
}
</style>
