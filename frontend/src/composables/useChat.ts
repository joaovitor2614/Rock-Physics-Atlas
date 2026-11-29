/**
 * Estado do chat. Cada pergunta é um POST /api/query independente: o backend
 * não guarda conversa, então o histórico existe só na tela.
 */
import { computed, ref } from 'vue'
import { api } from '@/api/client'
import type { ChunkHit, QueryResponse } from '@/api/types'

export interface ChatMessage {
  id: number
  role: 'user' | 'assistant'
  text: string
  pending?: boolean
  error?: string
  response?: QueryResponse
}

export interface Article {
  docId: string
  name: string
  pages: number[]
  hits: ChunkHit[]
  /** Números [n] da resposta que citam trechos deste artigo. */
  cited: number[]
}

const messages = ref<ChatMessage[]>([])
const loading = ref(false)
let seq = 0

/** Agrupa os hits por documento: citados primeiro, depois pelo melhor rank. */
export function groupByArticle(res: QueryResponse): Article[] {
  const cited = new Set(res.citations.map((c) => c.n))
  const byDoc = new Map<string, Article>()
  for (const h of res.hits) {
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

export function useChat() {
  /** Última resposta do assistente: é o que a barra de artigos mostra. */
  const latest = computed(() => [...messages.value].reverse().find((m) => m.role === 'assistant') ?? null)
  const articles = computed(() => (latest.value?.response ? groupByArticle(latest.value.response) : []))

  async function send(text: string) {
    const query = text.trim()
    if (!query || loading.value) return
    messages.value.push({ id: ++seq, role: 'user', text: query })
    messages.value.push({ id: ++seq, role: 'assistant', text: '', pending: true })
    // O item lido de volta da lista é o proxy reativo: alterá-lo atualiza a tela.
    const msg = messages.value[messages.value.length - 1]
    loading.value = true
    try {
      const res = await api.query(query)
      msg.response = res
      msg.text = res.answer
    } catch (e) {
      msg.error = e instanceof Error ? e.message : String(e)
    } finally {
      msg.pending = false
      loading.value = false
    }
  }

  return { messages, loading, latest, articles, send }
}
