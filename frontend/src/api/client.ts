/**
 * Acesso ao backend. Em desenvolvimento, o Vite encaminha /api para o FastAPI
 * (ver vite.config.ts: VITE_API_PROXY, padrão http://localhost:8000).
 */
import type { QueryResponse } from '@/types/query'

export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message)
  }
}

async function post<T>(path: string, body: unknown): Promise<T> {
  let res: Response
  try {
    res = await fetch(path, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    })
  } catch {
    throw new ApiError(0, 'Não foi possível falar com o backend. Ele está rodando?')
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
  return res.json() as Promise<T>
}

export const api = {
  /** POST /api/query: recupera os chunks e gera a resposta com o LLM. */
  query: (query: string) => post<QueryResponse>('/api/query', { query }),
}
