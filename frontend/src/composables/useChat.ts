/**
 * Estado do chat. Cada pergunta é um POST /api/query/stream independente: o
 * backend não guarda conversa, então o histórico existe só na tela.
 */
import { computed, ref } from 'vue'
import { api } from '@/api/client'
import type { Article } from '@/types/article'
import type { ChatMessage } from '@/types/chat'
import type { QueryResponse, StreamEvent } from '@/types/query'

const messages = ref<ChatMessage[]>([])
const loading = ref(false)
let seq = 0
let controller: AbortController | null = null

/** Agrupa os hits por documento: citados primeiro, depois pelo melhor rank. */
export function groupByArticle({ hits, citations }: Pick<QueryResponse, 'hits' | 'citations'>): Article[] {
  const cited = new Set(citations.map((c) => c.n))
  const byDoc = new Map<string, Article>()
  for (const h of hits) {
    let a = byDoc.get(h.doc_id)
    if (!a) {
      a = { docId: h.doc_id, name: h.source_file ?? h.doc_id, pages: [], hits: [], cited: [] }
      byDoc.set(h.doc_id, a)
    }
    a.hits.push(h)
    if (h.page !== null && !a.pages.includes(h.page)) a.pages.push(h.page)
    if (cited.has(h.rank)) a.cited.push(h.rank)
  }
  const out = [...byDoc.values()]
  for (const a of out) {
    a.pages.sort((x, y) => x - y)
    a.cited.sort((x, y) => x - y)
    a.hits.sort((x, y) => x.rank - y.rank)
  }
  return out.sort(
    (a, b) => Number(b.cited.length > 0) - Number(a.cited.length > 0) || a.hits[0].rank - b.hits[0].rank,
  )
}

function apply(msg: ChatMessage, event: StreamEvent) {
  switch (event.type) {
    case 'context':
      msg.hits = event.data.hits
      msg.status = 'generating'
      break
    case 'delta':
      msg.text += event.data.text
      break
    case 'reset':
      msg.text = ''
      msg.retryReason = event.data.reason
      break
    case 'done':
      msg.response = event.data
      msg.hits = event.data.hits
      msg.text = event.data.answer
      msg.retryReason = undefined
      msg.status = 'done'
      break
  }
}

export function useChat() {
  /** Última resposta do assistente: é o que a barra de artigos mostra. */
  const latest = computed(() => [...messages.value].reverse().find((m) => m.role === 'assistant') ?? null)
  // Não depende do texto: não é recalculado a cada pedaço que chega.
  const articles = computed(() => {
    const hits = latest.value?.hits
    return hits ? groupByArticle({ hits, citations: latest.value?.response?.citations ?? [] }) : []
  })

  async function send(text: string) {
    const query = text.trim()
    // Trava antes de qualquer outra coisa: um segundo envio (clique duplo,
    // Enter repetido) sai aqui enquanto a resposta não termina.
    if (!query || loading.value) return
    loading.value = true
    messages.value.push({ id: ++seq, role: 'user', text: query })
    messages.value.push({ id: ++seq, role: 'assistant', text: '', status: 'searching' })
    // O item lido de volta da lista é o proxy reativo: alterá-lo atualiza a tela.
    const msg = messages.value[messages.value.length - 1]
    const current = (controller = new AbortController())
    try {
      await api.queryStream(query, (event) => apply(msg, event), current.signal)
    } catch (e) {
      if (current.signal.aborted) {
        msg.status = 'stopped'
      } else {
        msg.status = 'error'
        msg.error = e instanceof Error ? e.message : String(e)
      }
    } finally {
      loading.value = false
    }
  }

  /** Interrompe a resposta em andamento; o backend encerra a geração. */
  function stop() {
    controller?.abort()
  }

  return { messages, loading, latest, articles, send, stop }
}
