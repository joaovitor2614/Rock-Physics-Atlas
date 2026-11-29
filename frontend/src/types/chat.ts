/** Mensagens do chat (ver composables/useChat.ts). */
import type { QueryResponse } from './query'

export interface ChatMessage {
  id: number
  role: 'user' | 'assistant'
  text: string
  /** Resposta ainda não chegou. */
  pending?: boolean
  /** Mensagem de erro da API (ex.: HTTP 503 com o Ollama fora do ar). */
  error?: string
  response?: QueryResponse
}
