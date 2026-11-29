/**
 * Contrato com o backend. Espelha backend/app/schemas/query.py (QueryResponse,
 * Citation) e backend/app/schemas/search.py (ChunkHit).
 */

export interface ChunkHit {
  /** Posição no contexto enviado ao LLM: é o [n] usado na resposta. */
  rank: number
  chunk_id: string
  doc_id: string
  source_file: string | null
  page: number | null
  type: string | null
  section: string | null
  caption: string | null
  text: string
  score: number
  dense_score: number
  sparse_score: number
  dense_rank: number | null
  sparse_rank: number | null
}

export interface Citation {
  n: number
  chunk_id: string
  doc_id: string
  source_file: string | null
  page: number | null
  section: string | null
  caption: string | null
}

export interface QueryResponse {
  query: string
  /** Resposta com marcadores [n] que remetem a `citations`. */
  answer: string
  insufficient_context: boolean
  citations: Citation[]
  /** Números da resposta sem correspondência literal nos trechos citados. */
  unverified_numbers: string[]
  warnings: string[]
  hits: ChunkHit[]
  model: string
  timings: { search_ms: number; generation_ms: number }
}
