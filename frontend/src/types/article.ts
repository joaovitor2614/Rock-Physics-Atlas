/** Artigo da barra direita: os hits de uma resposta agrupados por documento. */
import type { ChunkHit } from './query'

export interface Article {
  docId: string
  name: string
  pages: number[]
  hits: ChunkHit[]
  /** Números [n] da resposta que citam trechos deste artigo. */
  cited: number[]
}
