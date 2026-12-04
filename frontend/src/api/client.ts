/**
 * Acesso ao backend. Em desenvolvimento, o Vite encaminha /api para o FastAPI
 * (ver vite.config.ts: VITE_API_PROXY, padrão http://localhost:8000).
 */
import type { StreamEvent } from '@/types/query'

export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message)
  }
}

const UNREACHABLE = 'Não foi possível falar com o backend. Ele está rodando?'
const CUT_SHORT = 'A conexão com o backend caiu antes do fim da resposta.'

/** POST que devolve a resposta HTTP já conferida; o cancelamento passa adiante como AbortError. */
async function post(path: string, body: unknown, signal?: AbortSignal): Promise<Response> {
  let res: Response
  try {
    res = await fetch(path, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
      signal,
    })
  } catch (e) {
    if (signal?.aborted) throw e
    throw new ApiError(0, UNREACHABLE)
  }
  if (!res.ok) {
    // O FastAPI devolve {"detail": "..."}; o proxy do Vite, com o backend fora
    // do ar, devolve um corpo vazio.
    let detail = ''
    try {
      const data = await res.json()
      detail = typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail)
    } catch {
      /* corpo sem JSON */
    }
    throw new ApiError(res.status, detail || `O backend respondeu HTTP ${res.status}.`)
  }
  return res
}

/** Um bloco SSE ("event: x\ndata: {...}"). Blocos sem os dois campos são ignorados. */
function parseEvent(block: string): StreamEvent | null {
  let type = ''
  const data: string[] = []
  for (const line of block.split(/\r?\n/)) {
    if (line.startsWith('event:')) type = line.slice(6).trim()
    else if (line.startsWith('data:')) data.push(line.slice(5).trimStart())
  }
  if (!type || !data.length) return null
  return { type, data: JSON.parse(data.join('\n')) } as StreamEvent
}

/** Lê o corpo da resposta e entrega um bloco SSE (separado por linha em branco) por vez. */
async function* sseBlocks(body: ReadableStream<Uint8Array>): AsyncGenerator<string> {
  const reader = body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  try {
    for (;;) {
      const { done, value } = await reader.read()
      if (done) return
      // stream: true segura um caractere UTF-8 cortado entre dois pedaços.
      buffer += decoder.decode(value, { stream: true })
      const blocks = buffer.split(/\r?\n\r?\n/)
      buffer = blocks.pop() ?? ''
      yield* blocks
    }
  } finally {
    reader.cancel().catch(() => {})
  }
}

export const api = {
  /**
   * POST /api/query/stream. Chama `onEvent` a cada evento, até o `done`.
   * Rejeita com ApiError no evento `error` ou se a conexão cair antes do fim,
   * e com AbortError se `signal` for acionado.
   */
  async queryStream(query: string, onEvent: (event: StreamEvent) => void, signal?: AbortSignal) {
    const res = await post('/api/query/stream', { query }, signal)
    if (!res.body) throw new ApiError(0, CUT_SHORT)
    try {
      for await (const block of sseBlocks(res.body)) {
        const event = parseEvent(block)
        if (!event) continue
        if (event.type === 'error') throw new ApiError(event.data.status, event.data.detail)
        onEvent(event)
        if (event.type === 'done') return
      }
    } catch (e) {
      if (signal?.aborted || e instanceof ApiError) throw e
      throw new ApiError(0, CUT_SHORT)
    }
    throw new ApiError(0, CUT_SHORT)
  },
}
