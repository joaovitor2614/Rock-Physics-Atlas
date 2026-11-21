import type { Fluid, Lithology, Method, Origin, ReviewReason, ValidationStatus } from './types'

export const LITHOLOGIES: { key: Lithology; label: string; inScope: boolean }[] = [
  { key: 'sandstone', label: 'Arenito limpo', inScope: true },
  { key: 'shaly-sand', label: 'Arenito argiloso', inScope: true },
  { key: 'unconsolidated', label: 'Areia inconsolidada', inScope: true },
  { key: 'siltstone', label: 'Siltito', inScope: true },
  { key: 'shale', label: 'Folhelho', inScope: true },
  { key: 'carbonate', label: 'Carbonato', inScope: false },
]

export const lithologyLabel = (k: Lithology) => LITHOLOGIES.find((l) => l.key === k)?.label ?? k

export const ORIGIN_LABEL: Record<Origin, string> = { measured: 'Medido', cited: 'Citado' }

export const STATUS_LABEL: Record<ValidationStatus, string> = {
  ok: 'Validado',
  warn: 'Alerta',
  error: 'Erro',
  pending: 'Não revisado',
}

export const FLUID_LABEL: Record<Fluid, string> = {
  brine: 'Salmoura',
  oil: 'Óleo',
  gas: 'Gás',
  dry: 'Seco',
  unknown: 'Não informado',
}

export const METHOD_LABEL: Record<Method, string> = {
  log: 'Perfil de poço',
  core: 'Laboratório (plugue)',
  'model-calibration': 'Calibração de modelo',
}

export const REVIEW_REASON_LABEL: Record<ReviewReason, string> = {
  unit: 'Unidade inconsistente',
  range: 'Fora da faixa física',
  sign: 'Sinal possivelmente perdido',
  origin: 'Medido ou citado?',
  footnote: 'Nota não resolvida',
}

/** Propriedades com símbolo, unidade e formatação (pt-BR, vírgula decimal). */
export const PROPERTIES = {
  porosity: { symbol: 'φ', name: 'Porosidade', unit: '%', scale: 100, digits: 1 },
  vp: { symbol: 'Vp', name: 'Velocidade P', unit: 'km/s', scale: 1, digits: 2 },
  vs: { symbol: 'Vs', name: 'Velocidade S', unit: 'km/s', scale: 1, digits: 2 },
  rho: { symbol: 'ρ', name: 'Densidade', unit: 'g/cm³', scale: 1, digits: 2 },
} as const

export type PropKey = keyof typeof PROPERTIES

export function fmt(value: number | null | undefined, digits = 2): string {
  if (value === null || value === undefined || Number.isNaN(value)) return '—'
  return value.toLocaleString('pt-BR', { minimumFractionDigits: digits, maximumFractionDigits: digits })
}

export function fmtProp(key: PropKey, value: number | null | undefined): string {
  if (value === null || value === undefined) return '—'
  const p = PROPERTIES[key]
  return fmt(value * p.scale, p.digits)
}
