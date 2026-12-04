/** Mensagens do chat (ver composables/useChat.ts). */
import type { ChunkHit, QueryResponse } from './query'

/**
 * Andamento de uma resposta: `searching` (aguardando os trechos), `generating`
 * (texto chegando), e no fim `done`, `stopped` (pelo usuário) ou `error`.
 */
export type AnswerStatus = 'searching' | 'generating' | 'done' | 'stopped' | 'error'

export interface ChatMessage {
  id: number
  role: 'user' | 'assistant'
  /** Antes de `done`, o texto é parcial e não foi verificado. */
  text: string
  status?: AnswerStatus
  /** Trechos recuperados; chegam antes do texto. */
  hits?: ChunkHit[]
  /** Aviso de que o backend descartou o texto e está gerando de novo. */
  retryReason?: string
  /** Mensagem de erro da API (ex.: 503 com o Ollama fora do ar). */
  error?: string
  /** Resposta completa e verificada; só existe com `done`. */
  response?: QueryResponse
}
