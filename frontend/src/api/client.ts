/**
 * Camada de acesso a dados. Hoje devolve os dados de demonstração com um
 * pequeno atraso; quando o FastAPI existir, cada função vira um fetch em /api.
 */
import { RECORDS } from './mock'
import type { SampleRecord } from './types'

const delay = <T,>(value: T, ms = 450) => new Promise<T>((resolve) => setTimeout(() => resolve(value), ms))

export const api = {
  /** GET /api/records?q=... */
  searchRecords: (_query: string): Promise<SampleRecord[]> => delay(RECORDS),
  /** GET /api/records/:id */
  getRecord: (id: string): Promise<SampleRecord | undefined> => delay(RECORDS.find((r) => r.id === id), 250),
}
