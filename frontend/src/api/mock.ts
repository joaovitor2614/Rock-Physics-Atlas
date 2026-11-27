/**
 * Dados de demonstração enquanto o backend não existe.
 *
 * - Documentos: metadados reais do corpus (source/articles), com contagens de
 *   páginas e chunks tiradas de data/parsed/*.jsonl.
 * - Registros com `demo: false`: valores e trechos reais desses documentos.
 * - Registros com `demo: true`: amostras sintéticas, geradas a partir de
 *   tendências publicadas, só para povoar o crossplot. Elas pertencem ao
 *   documento "demo" e nunca são atribuídas a um artigo real.
 */
import type { Fluid, Lithology, Method, SampleRecord, SourceDoc, ValidationCheck } from './types'

const allDone = { parse: 'done', chunk: 'done', embed: 'cached' } as const

export const DOCUMENTS: SourceDoc[] = [
  {
    docId: '371-DISSERT-Mario-Florencio-2021',
    sourceFile: '371-DISSERT-Mario-Florencio-2021.pdf',
    title:
      'Modelagem de física de rochas e análise dos coeficientes de reflexão e dos atributos elásticos dos reservatórios turbidíticos maastrichtianos do Campo de Roncador, Bacia de Campos',
    authors: ['Mario Florencio Barreto Paiva'],
    venue: 'Dissertação de mestrado, UFF',
    year: 2021,
    pages: 214,
    chunks: { text: 533, table: 29 },
    scope: 'siliciclastic',
    license: 'verify',
    stages: { ...allDone, extract: 'done', validate: 'running' },
    values: 41,
  },
  {
    docId: 'Multiple response nonlinear regression applied to simultaneous density, vp and vs rock physics calibration and related statistical analysis ',
    sourceFile:
      'Multiple response nonlinear regression applied to simultaneous density, vp and vs rock physics calibration and related statistical analysis .pdf',
    title:
      'Multiple response nonlinear regression applied to simultaneous density, Vp and Vs rock physics calibration and related statistical analysis',
    authors: ['Erick C. S. Talarico', 'Hélio Lopes', 'Simone D. J. Barbosa', 'Sinésio Pesco'],
    venue: '15º Congresso Internacional da SBGf',
    year: 2017,
    pages: 6,
    chunks: { text: 34, table: 3 },
    scope: 'siliciclastic',
    license: 'verify',
    stages: { ...allDone, extract: 'done', validate: 'done' },
    values: 14,
  },
  {
    docId: '0GKQNBWLG8',
    sourceFile: '0GKQNBWLG8.pdf',
    title: 'Fluid Substitution in Turbiditic Reservoirs',
    authors: ['Jhefferson Cruz', 'Matheus Nilo', 'Wagner Lupinacci'],
    venue: '19º Congresso Internacional da SBGf',
    year: 2025,
    pages: 6,
    chunks: { text: 13, table: 0 },
    scope: 'siliciclastic',
    license: 'verify',
    stages: { ...allDone, extract: 'queued', validate: 'queued' },
    values: 0,
  },
  {
    docId: 'PBPV7Q89BN',
    sourceFile: 'PBPV7Q89BN.pdf',
    title: 'Comparative Analysis of Seismic Inversion and Petroelastic Impedance Models in Marlim Sul Field, Campos Basin',
    authors: ['Rosenberg Lima', 'Fernando Moraes'],
    venue: '19º Congresso Internacional da SBGf',
    year: 2025,
    pages: 5,
    chunks: { text: 17, table: 0 },
    scope: 'siliciclastic',
    license: 'verify',
    stages: { ...allDone, extract: 'failed', validate: 'queued' },
    values: 0,
  },
  {
    docId: '127120210728120616vasquez_21',
    sourceFile: '127120210728120616vasquez_21.pdf',
    title: 'Yet More Insights on the Petrogeophysics of Pre-salt Rocks from Brazil',
    authors: ['Guilherme F. Vasquez', 'Marcio J. Morschbacher', 'Julio C. R. Justen', 'et al.'],
    venue: '17º Congresso Internacional da SBGf',
    year: 2021,
    pages: 6,
    chunks: { text: 32, table: 1 },
    scope: 'carbonate',
    license: 'verify',
    stages: { ...allDone, extract: 'skipped', validate: 'skipped' },
    values: 0,
  },
  {
    docId: 'd41d8cd98f00b204e9800998ecf8427eRock-physics-assisted interpretation of elastic property response of the geological environments in the Buzios field',
    sourceFile:
      'd41d8cd98f00b204e9800998ecf8427eRock-physics-assisted interpretation of elastic property response of the geological environments in the Buzios field.pdf',
    title: 'Rock-physics-assisted interpretation of elastic property response of geological environments in the Buzios field, Brazilian pre-salt',
    authors: ['Leonardo Teixeira', 'Maria Taryn Relvas Campos', 'Julia Guerrero', 'et al.'],
    venue: '18º Congresso Internacional da SBGf',
    year: 2023,
    pages: 7,
    chunks: { text: 40, table: 0 },
    scope: 'carbonate',
    license: 'verify',
    stages: { ...allDone, extract: 'skipped', validate: 'skipped' },
    values: 0,
  },
  {
    docId: 'AZRKQ7L68L',
    sourceFile: 'AZRKQ7L68L.pdf',
    title: 'Influence of Pressure and Temperature on Elastic Wave Propagation in Brazilian Pre-salt Carbonate',
    authors: ['Lucas Cesar Oliveira', 'Roseane Misságia', 'Marco Ceia', 'et al.'],
    venue: '19º Congresso Internacional da SBGf',
    year: 2025,
    pages: 2,
    chunks: { text: 5, table: 0 },
    scope: 'carbonate',
    license: 'verify',
    stages: { ...allDone, extract: 'skipped', validate: 'skipped' },
    values: 0,
  },
]

export const DEMO_DOC: SourceDoc = {
  docId: 'demo',
  sourceFile: '—',
  title: 'Amostras sintéticas para demonstração da interface',
  authors: ['RockPhys Atlas'],
  venue: 'Gerado localmente',
  year: 2026,
  pages: 1,
  chunks: { text: 0, table: 0 },
  scope: 'demo',
  license: 'n/a',
  stages: { parse: 'skipped', chunk: 'skipped', embed: 'skipped', extract: 'skipped', validate: 'skipped' },
  values: 0,
}

export const docById = (id: string) => DOCUMENTS.find((d) => d.docId === id) ?? DEMO_DOC

const PAIVA = DOCUMENTS[0].docId

const ok = (id: string, label: string, detail: string): ValidationCheck => ({ id, label, status: 'ok', detail })
const warn = (id: string, label: string, detail: string): ValidationCheck => ({ id, label, status: 'warn', detail })

/* ------------------------------------------------------------------ */
/* Registros reais (trechos copiados de data/parsed)                    */
/* ------------------------------------------------------------------ */

const T16_SNIPPET =
  'Tabela 16: Dados estatísticos entre os perfis elásticos Vp, Vs e RhoB originais e os\n' +
  '| 9 RO 20 RJS | (RO330B) | Atributo | Valor médio original | Valor médio estimado (PC) | Valor médio estimado (DS) |\n' +
  '| 9 RO 20 RJS | (RO330B) | Vp (Km/s) | 2,654 | 2,794 | 2,54 |\n' +
  '| 9 RO 20 RJS | (RO330B) | Vs (Km/s) | 1,098 | 1,264 | 1,06 |\n' +
  '| 9 RO 20 RJS | (RO330B) | RhoB | 2,22 | 2,15 | 2,14 |'

const T9_SNIPPET =
  'Tabela 9: Valores médios das propriedades petrofísicas distribuídos por intervalos.\n' +
  '| Intervalo | PHIT | PHIE | Swt | Sot | Vcl | Vsh |\n' +
  '| RO 200 | 0,26 | 0,24 | 0,41 | 0,47 | 0,24 | 0,47 |\n' +
  '| RO 300 | 0,26 | 0,22 | 0,37 | 0,61 | 0,20 | 0,42 |\n' +
  '| RO 400 | 0,20 | 0,19 | 0,92 | 0,08 | 0,39 | 0,49 |\n' +
  '| Overburden | 0,17 | N/D | 1 | N/D | 0,91 | 0,98 |\n' +
  '| Underburden | 0,15 | N/D | 1 | N/D | 0,73 | 0,93 |'

const T6_SNIPPET =
  'Tabela 6: Valore das propriedades elásticas para os minerais mais comuns na\n' +
  '| Tipo | K0 (GPa) | μ0 (GPa) | Rho (g/cm3) | Vp (m/s) | Vs (m/s) |\n' +
  '| Quartzo | 36,6 | 45 | 2,65 | 6.038 | 4.121 |\n' +
  '| Folhelho* | 12,18 | 3,32 | 2,3 | 2.687 | 1.201 |\n' +
  '| Argila Seca | 21,1 | 8,5 | 2,67 | 3.539 | 1.784 |'

const paivaProv = (page: number, chunk: string, caption: string, section: string, snippet: string, highlight: string[]) => ({
  docId: PAIVA,
  page,
  chunkId: `${PAIVA}:${chunk}`,
  caption,
  section,
  snippet,
  highlight,
})

const base = {
  field: 'Roncador',
  peff: null,
  model: null,
  citedFrom: null,
  demo: false,
} as const

export const REAL_RECORDS: SampleRecord[] = [
  {
    ...base,
    id: 'paiva-t14-ro20',
    label: '9 RO 20 RJS, RO330B',
    lithology: 'sandstone',
    porosity: null,
    vp: 2.654,
    vs: 1.098,
    rho: 2.22,
    fluid: 'unknown',
    method: 'log',
    origin: 'measured',
    status: 'ok',
    checks: [
      ok('unit', 'Unidade', 'Cabeçalho declara Km/s; valores entre 1 e 7 são compatíveis.'),
      ok('range', 'Faixa física', 'Vp 2,65 km/s e ρ 2,22 g/cm³ estão na faixa de arenitos turbidíticos.'),
      ok('ratio', 'Vp/Vs', 'Vp/Vs = 2,42, acima do limite físico de √2.'),
      ok('origin', 'Origem', 'Coluna "Valor médio original" se refere aos perfis do próprio estudo.'),
    ],
    provenance: paivaProv(
      159,
      't14',
      'Tabela 16: Dados estatísticos entre os perfis elásticos Vp, Vs e RhoB originais e os',
      '5 Vertical Effective Stress',
      T16_SNIPPET,
      ['2,654', '1,098', '2,22'],
    ),
  },
  ...(
    [
      ['RO 200', 0.26, 'shaly-sand', '0,26 | 0,24 | 0,41'],
      ['RO 300', 0.26, 'shaly-sand', '0,26 | 0,22 | 0,37'],
      ['RO 400', 0.2, 'shaly-sand', '0,20 | 0,19 | 0,92'],
      ['Overburden', 0.17, 'shale', '0,17 | N/D | 1'],
      ['Underburden', 0.15, 'shale', '0,15 | N/D | 1'],
    ] as const
  ).map(
    ([interval, phi, litho, hl]): SampleRecord => ({
      ...base,
      id: `paiva-t11-${interval.toLowerCase().replace(/\s/g, '')}`,
      label: `Intervalo ${interval} (média)`,
      lithology: litho as Lithology,
      porosity: phi,
      vp: null,
      vs: null,
      rho: null,
      fluid: interval.startsWith('RO') ? 'oil' : 'brine',
      method: 'log',
      origin: 'measured',
      status: 'ok',
      checks: [
        ok('unit', 'Unidade', 'PHIT em fração (v/v); convertido para %.'),
        ok('range', 'Faixa física', `φ = ${Math.round(phi * 100)} % é plausível para o intervalo.`),
        warn('litho', 'Litologia', `Inferida de Vcl na mesma linha; o trecho não nomeia a rocha.`),
      ],
      provenance: paivaProv(
        126,
        't11',
        'Tabela 9: Valores médios das propriedades petrofísicas distribuídos por intervalos.',
        '6.4. Análise de Física de Rochas',
        T9_SNIPPET,
        [hl],
      ),
    }),
  ),
  {
    ...base,
    id: 'paiva-t6-folhelho',
    label: 'Folhelho* (tabela de minerais)',
    lithology: 'shale',
    field: null,
    porosity: null,
    vp: 2.687,
    vs: 1.201,
    rho: 2.3,
    fluid: 'unknown',
    method: 'model-calibration',
    origin: 'cited',
    citedFrom: 'Literatura (fonte não identificada no trecho)',
    status: 'warn',
    checks: [
      ok('unit', 'Unidade', '"2.687 m/s" lido com ponto como separador de milhar: 2,687 km/s.'),
      ok('range', 'Faixa física', 'Valores compatíveis com folhelho.'),
      warn('footnote', 'Nota de rodapé', 'O asterisco em "Folhelho*" remete a uma nota fora do chunk.'),
      ok('origin', 'Origem', 'Tabela de propriedades de minerais da literatura: classificado como citado.'),
    ],
    provenance: paivaProv(
      70,
      't6',
      'Tabela 6: Valore das propriedades elásticas para os minerais mais comuns na',
      '6. Mudança de VP',
      T6_SNIPPET,
      ['2,3', '2.687', '1.201'],
    ),
  },
]

/* ------------------------------------------------------------------ */
/* Amostras sintéticas                                                  */
/* ------------------------------------------------------------------ */

function mulberry32(seed: number) {
  return () => {
    seed |= 0
    seed = (seed + 0x6d2b79f5) | 0
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed)
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

const rand = mulberry32(20211)
const between = (a: number, b: number) => a + (b - a) * rand()
const gauss = () => {
  const u = rand() || 1e-9
  const v = rand()
  return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * v)
}
const pick = <T,>(xs: readonly T[]) => xs[Math.floor(rand() * xs.length)]

interface Trend {
  litho: Lithology
  n: number
  phi: [number, number]
  /** Vp(φ) em km/s, com espalhamento. */
  vp: (phi: number) => number
  vpNoise: number
  matrixRho: number
  /** Vs a partir de Vp (Greenberg-Castagna / linha de lama). */
  vs: (vp: number) => number
}

const TRENDS: Trend[] = [
  { litho: 'sandstone', n: 46, phi: [0.17, 0.33], vp: (p) => 5.25 - 6.6 * p, vpNoise: 0.13, matrixRho: 2.65, vs: (v) => 0.80416 * v - 0.85588 },
  { litho: 'shaly-sand', n: 30, phi: [0.13, 0.27], vp: (p) => 4.95 - 6.9 * p, vpNoise: 0.14, matrixRho: 2.67, vs: (v) => 0.79 * v - 0.86 },
  { litho: 'unconsolidated', n: 14, phi: [0.3, 0.38], vp: (p) => 3.95 - 4.6 * p, vpNoise: 0.1, matrixRho: 2.65, vs: (v) => 0.80416 * v - 0.85588 },
  { litho: 'siltstone', n: 12, phi: [0.09, 0.2], vp: (p) => 4.25 - 5.2 * p, vpNoise: 0.12, matrixRho: 2.68, vs: (v) => 0.8 * v - 0.95 },
  { litho: 'shale', n: 22, phi: [0.07, 0.19], vp: (p) => 3.75 - 5.4 * p, vpNoise: 0.15, matrixRho: 2.7, vs: (v) => 0.8621 * v - 1.1724 },
]

const WELLS = ['9 RO 31A RJS', '9 RO 04 RJS', '9 RO 30 RJS', '1 RJS 513 RJ', '9 RO 23 RJS', '7 MLS 112D RJS', '3 RJS 0619']
const INTERVALS = ['RO210', 'RO310', 'RO320', 'RO330A', 'RO330B', 'RO410']
const FIELDS = ['Roncador', 'Roncador', 'Roncador', 'Marlim Sul', 'Marlim Sul', 'Albacora']
const FLUIDS: Fluid[] = ['brine', 'brine', 'brine', 'oil', 'oil', 'gas', 'unknown']
const METHODS: Method[] = ['core', 'core', 'log', 'log', 'model-calibration']

function synthChecks(status: SampleRecord['status'], peff: number | null): ValidationCheck[] {
  const checks: ValidationCheck[] = [
    ok('unit', 'Unidade', 'Unidades declaradas no cabeçalho da tabela.'),
    ok('range', 'Faixa física', 'Vp, Vs, ρ e φ dentro das faixas da litologia.'),
    ok('ratio', 'Vp/Vs', 'Acima de √2.'),
  ]
  if (peff === null) checks.push(warn('peff', 'Pressão efetiva', 'Não informada no trecho; valor deixado em branco.'))
  if (status === 'warn') checks.push(warn('origin', 'Origem', 'Trecho cita outro trabalho na mesma frase; confirmar se é medido.'))
  if (status === 'error')
    checks.splice(1, 1, { id: 'range', label: 'Faixa física', status: 'error', detail: 'Vp acima da curva de Voigt para o φ informado.' })
  if (status === 'pending') checks.push({ id: 'review', label: 'Revisão', status: 'pending', detail: 'Aguardando revisão humana.' })
  return checks
}

function synthesize(): SampleRecord[] {
  const out: SampleRecord[] = []
  let k = 0
  for (const t of TRENDS) {
    for (let i = 0; i < t.n; i++) {
      k++
      const phi = between(t.phi[0], t.phi[1])
      const vp = t.vp(phi) + gauss() * t.vpNoise
      const vs = Math.max(0.35, t.vs(vp) + gauss() * 0.06)
      const fluidRho = 1.03
      const rho = t.matrixRho * (1 - phi) + fluidRho * phi + gauss() * 0.02
      const peffRoll = rand()
      const peff = peffRoll < 0.18 ? null : Math.round(between(5, 40))
      const statusRoll = rand()
      const status: SampleRecord['status'] = statusRoll < 0.76 ? 'ok' : statusRoll < 0.89 ? 'warn' : statusRoll < 0.95 ? 'pending' : 'error'
      const origin = rand() < 0.22 ? 'cited' : 'measured'
      const well = pick(WELLS)
      const interval = pick(INTERVALS)
      const fluid = pick(FLUIDS)
      out.push({
        id: `demo-${String(k).padStart(3, '0')}`,
        label: `${well}, ${interval}`,
        lithology: t.litho,
        field: pick(FIELDS),
        porosity: phi,
        vp,
        vs,
        rho,
        peff,
        fluid,
        method: pick(METHODS),
        model: rand() < 0.3 ? 'Gassmann' : null,
        origin,
        citedFrom: origin === 'cited' ? pick(['Han et al. (1986)', 'Vernik (1998)', 'Castagna et al. (1985)']) : null,
        status,
        checks: synthChecks(status, peff),
        provenance: {
          docId: 'demo',
          page: 1,
          chunkId: `demo:t${k}`,
          caption: null,
          section: 'Demonstração',
          snippet: 'Registro sintético: não há trecho de origem.',
          highlight: [],
        },
        demo: true,
      })
    }
  }
  return out
}

export const RECORDS: SampleRecord[] = [...REAL_RECORDS, ...synthesize()]
