/**
 * Tipos do contrato entre frontend e backend (FastAPI, ainda não implementado).
 * Espelham o schema de registro do README: litologia, propriedades com unidade,
 * condições, modelo, origem (medido/citado) e proveniência por valor.
 */

export type Lithology =
  | 'sandstone'
  | 'shaly-sand'
  | 'siltstone'
  | 'shale'
  | 'unconsolidated'
  | 'carbonate'

export type Origin = 'measured' | 'cited'
export type ValidationStatus = 'ok' | 'warn' | 'error' | 'pending'
export type Fluid = 'brine' | 'oil' | 'gas' | 'dry' | 'unknown'
export type Method = 'log' | 'core' | 'model-calibration'

/** Propriedades que o MVP extrai. Velocidades em km/s, densidade em g/cm³, porosidade em fração. */
export type PropertyKey = 'porosity' | 'vp' | 'vs' | 'rho'

export interface ValidationCheck {
  id: string
  label: string
  status: ValidationStatus
  detail: string
}

export interface Provenance {
  docId: string
  page: number
  chunkId: string
  caption: string | null
  section: string
  /** Trecho do chunk como está no JSONL (data/parsed), sem reescrita. */
  snippet: string
  /** Substrings do trecho que correspondem aos valores extraídos. */
  highlight: string[]
}

export interface SampleRecord {
  id: string
  label: string
  lithology: Lithology
  field: string | null
  porosity: number | null
  vp: number | null
  vs: number | null
  rho: number | null
  /** Pressão efetiva em MPa. */
  peff: number | null
  fluid: Fluid
  method: Method
  model: string | null
  origin: Origin
  /** Para valores citados: trabalho de onde o artigo reproduziu o valor. */
  citedFrom: string | null
  status: ValidationStatus
  checks: ValidationCheck[]
  provenance: Provenance
  /** Registro sintético, só para demonstrar a interface. */
  demo: boolean
}

export type PipelineStage = 'parse' | 'chunk' | 'embed' | 'extract' | 'validate'
export type StageState = 'done' | 'cached' | 'running' | 'queued' | 'skipped' | 'failed'

export interface SourceDoc {
  docId: string
  sourceFile: string
  title: string
  authors: string[]
  venue: string
  year: number
  pages: number
  chunks: { text: number; table: number }
  scope: 'siliciclastic' | 'carbonate' | 'demo'
  license: 'verify' | 'cc-by' | 'n/a'
  stages: Record<PipelineStage, StageState>
  values: number
}

export type ReviewReason = 'unit' | 'range' | 'sign' | 'origin' | 'footnote'

export interface ReviewField {
  key: string
  label: string
  extracted: string
  unit: string
  suggestion?: string
}

export interface ReviewItem {
  id: string
  reason: ReviewReason
  title: string
  summary: string
  provenance: Provenance
  fields: ReviewField[]
  checks: ValidationCheck[]
  demo: boolean
}

export interface Filters {
  lithologies: Lithology[]
  origins: Origin[]
  statuses: ValidationStatus[]
  fluids: Fluid[]
  methods: Method[]
  porosity: [number, number]
  peff: [number, number]
  includeMissingPeff: boolean
}
