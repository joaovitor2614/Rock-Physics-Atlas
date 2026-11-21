/**
 * Camada de acesso a dados. Hoje devolve os dados de demonstração com um
 * pequeno atraso; quando o FastAPI existir, cada função vira um fetch em /api.
 */
import { DOCUMENTS, EVAL, RECORDS, REVIEW_ITEMS, docById } from './mock'
import type { ReviewItem, SampleRecord, SourceDoc } from './types'

const delay = <T,>(value: T, ms = 450) => new Promise<T>((resolve) => setTimeout(() => resolve(value), ms))

export const api = {
  /** GET /api/records?q=... */
  searchRecords: (_query: string): Promise<SampleRecord[]> => delay(RECORDS),
  /** GET /api/records/:id */
  getRecord: (id: string): Promise<SampleRecord | undefined> => delay(RECORDS.find((r) => r.id === id), 250),
  /** GET /api/documents */
  listDocuments: (): Promise<SourceDoc[]> => delay(DOCUMENTS, 300),
  /** GET /api/documents/:id */
  getDocument: (id: string): Promise<SourceDoc> => delay(docById(id), 250),
  /** GET /api/review */
  listReview: (): Promise<ReviewItem[]> => delay(REVIEW_ITEMS, 300),
  /** GET /api/eval */
  getEval: () => delay(EVAL, 300),
}
