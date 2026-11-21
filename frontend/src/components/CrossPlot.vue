<script lang="ts">
import type { SampleRecord } from '@/api/types'

export type AxisPreset = 'vp-phi' | 'vs-vp' | 'rho-phi'

interface AxisDef {
  key: 'porosity' | 'vp' | 'vs' | 'rho'
  label: string
  unit: string
  min: number
  max: number
  step: number
  /** Converte o valor armazenado para a unidade do eixo. */
  scale: number
  digits: number
}

interface ModelCurve {
  id: string
  label: string
  note: string
  dash: string
  /** y(x) nas unidades do eixo; null fora do domínio de validade. */
  f: (x: number) => number | null
}

const PHI: AxisDef = { key: 'porosity', label: 'Porosidade φ', unit: '%', min: 0, max: 40, step: 5, scale: 100, digits: 1 }
const VP_Y: AxisDef = { key: 'vp', label: 'Vp', unit: 'km/s', min: 1.5, max: 5, step: 0.5, scale: 1, digits: 2 }
const VP_X: AxisDef = { ...VP_Y, min: 1.5, max: 4.5 }
const VS: AxisDef = { key: 'vs', label: 'Vs', unit: 'km/s', min: 0.4, max: 2.8, step: 0.4, scale: 1, digits: 2 }
const RHO: AxisDef = { key: 'rho', label: 'Densidade ρ', unit: 'g/cm³', min: 1.9, max: 2.75, step: 0.1, scale: 1, digits: 2 }

/* Constantes dos modelos: quartzo e água da Tabela 6 e da Tabela 8 de Paiva (2021). */
const V_QZ = 6.038
const V_W = 1.64

export const PRESETS: Record<AxisPreset, { x: AxisDef; y: AxisDef; label: string; models: ModelCurve[] }> = {
  'vp-phi': {
    x: PHI,
    y: VP_Y,
    label: 'Vp × φ',
    models: [
      {
        id: 'han',
        label: 'Han et al. (1986)',
        note: 'Arenitos limpos saturados, 40 MPa: Vp = 5,59 − 6,93φ',
        dash: '',
        f: (p) => (p <= 36 ? 5.59 - 6.93 * (p / 100) : null),
      },
      {
        id: 'raymer',
        label: 'Raymer-Hunt-Gardner',
        note: 'Vp = (1 − φ)² Vqz + φ Vágua, válido até φ = 37 %',
        dash: '6 3',
        f: (p) => (p <= 37 ? (1 - p / 100) ** 2 * V_QZ + (p / 100) * V_W : null),
      },
      {
        id: 'wyllie',
        label: 'Wyllie (tempo médio)',
        note: '1/Vp = φ/Vágua + (1 − φ)/Vqz',
        dash: '2 3',
        f: (p) => 1 / (p / 100 / V_W + (1 - p / 100) / V_QZ),
      },
    ],
  },
  'vs-vp': {
    x: VP_X,
    y: VS,
    label: 'Vs × Vp',
    models: [
      {
        id: 'gc-sand',
        label: 'Greenberg-Castagna, arenito',
        note: 'Vs = 0,80416 Vp − 0,85588',
        dash: '',
        f: (v) => 0.80416 * v - 0.85588,
      },
      {
        id: 'mudrock',
        label: 'Linha de lama (Castagna, 1985)',
        note: 'Vs = 0,8621 Vp − 1,1724',
        dash: '6 3',
        f: (v) => 0.8621 * v - 1.1724,
      },
      {
        id: 'limit',
        label: 'Limite Vp/Vs = √2',
        note: 'Abaixo desta linha o coeficiente de Poisson seria negativo',
        dash: '1 3',
        f: (v) => v / Math.SQRT2,
      },
    ],
  },
  'rho-phi': {
    x: PHI,
    y: RHO,
    label: 'ρ × φ',
    models: [
      {
        id: 'qz-water',
        label: 'Quartzo + água',
        note: 'ρ = 2,65 − 1,65φ (Paiva, 2021, eq. 3.3)',
        dash: '',
        f: (p) => 2.65 - 1.65 * (p / 100),
      },
    ],
  },
}

export function valueOf(r: SampleRecord, a: AxisDef): number | null {
  const v = r[a.key]
  return v === null ? null : v * a.scale
}
</script>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { lithologyLabel, fmt, ORIGIN_LABEL } from '@/api/vocab'

const props = defineProps<{
  records: SampleRecord[]
  preset: AxisPreset
  selectedId: string | null
  hoveredId: string | null
  hiddenModels: string[]
}>()
const emit = defineEmits<{ select: [string]; hover: [string | null] }>()

const host = ref<HTMLDivElement | null>(null)
const W = ref(720)
const H = ref(420)
let ro: ResizeObserver | null = null
onMounted(() => {
  ro = new ResizeObserver(([e]) => {
    W.value = Math.max(320, e.contentRect.width)
    H.value = Math.max(240, e.contentRect.height)
  })
  if (host.value) ro.observe(host.value)
})
onBeforeUnmount(() => ro?.disconnect())

const M = { top: 14, right: 20, bottom: 44, left: 56 }
const def = computed(() => PRESETS[props.preset])
const iw = computed(() => W.value - M.left - M.right)
const ih = computed(() => H.value - M.top - M.bottom)
const sx = (v: number) => M.left + ((v - def.value.x.min) / (def.value.x.max - def.value.x.min)) * iw.value
const sy = (v: number) => M.top + ih.value - ((v - def.value.y.min) / (def.value.y.max - def.value.y.min)) * ih.value

const ticks = (a: AxisDef) => {
  const out: number[] = []
  for (let v = a.min; v <= a.max + 1e-9; v += a.step) out.push(Math.round(v * 1000) / 1000)
  return out
}
const xTicks = computed(() => ticks(def.value.x))
const yTicks = computed(() => ticks(def.value.y))

const points = computed(() =>
  props.records
    .map((r) => {
      const x = valueOf(r, def.value.x)
      const y = valueOf(r, def.value.y)
      if (x === null || y === null) return null
      return { r, x, y, cx: sx(x), cy: sy(y) }
    })
    .filter((p): p is NonNullable<typeof p> => p !== null),
)

const curves = computed(() =>
  def.value.models
    .filter((m) => !props.hiddenModels.includes(m.id))
    .map((m) => {
      const pts: string[] = []
      let last: { x: number; y: number } | null = null
      const n = 80
      for (let i = 0; i <= n; i++) {
        const x = def.value.x.min + ((def.value.x.max - def.value.x.min) * i) / n
        const y = m.f(x)
        if (y === null || y < def.value.y.min || y > def.value.y.max) continue
        pts.push(`${sx(x).toFixed(1)},${sy(y).toFixed(1)}`)
        last = { x, y }
      }
      return { ...m, d: pts.length ? `M${pts.join('L')}` : '', end: last ? { x: sx(last.x), y: sy(last.y) } : null }
    }),
)

/** Rótulos no fim de cada curva, afastados verticalmente para não se sobrepor. */
const labels = computed(() => {
  const ls = curves.value
    .filter((c) => c.end)
    .map((c) => ({ id: c.id, text: c.label, x: Math.min(c.end!.x, M.left + iw.value) - 4, y: c.end!.y - 6 }))
    .sort((a, b) => a.y - b.y)
  for (let i = 1; i < ls.length; i++) if (ls[i].y - ls[i - 1].y < 14) ls[i].y = ls[i - 1].y + 14
  return ls
})

const selected = computed(() => points.value.find((p) => p.r.id === props.selectedId) ?? null)
const hovered = computed(() => points.value.find((p) => p.r.id === props.hoveredId) ?? null)

const tooltip = computed(() => {
  const p = hovered.value
  if (!p) return null
  const left = p.cx + 14 + 220 > W.value ? p.cx - 14 - 220 : p.cx + 14
  const top = Math.min(Math.max(p.cy - 40, 4), H.value - 110)
  return { p, left, top }
})

/* Ordem de desenho: citados por cima dos medidos, selecionado por último. */
const drawOrder = computed(() =>
  [...points.value].sort((a, b) => (a.r.origin === b.r.origin ? 0 : a.r.origin === 'cited' ? 1 : -1)),
)

const summary = computed(
  () =>
    `Crossplot ${def.value.label} com ${points.value.length} registros. ` +
    `Use a tabela abaixo para navegar pelos registros com o teclado.`,
)

</script>

<template>
  <div ref="host" class="plot">
    <svg :width="W" :height="H" role="img" :aria-label="summary" @mouseleave="emit('hover', null)">
      <defs>
        <clipPath id="plot-area">
          <rect :x="M.left" :y="M.top" :width="iw" :height="ih" />
        </clipPath>
      </defs>

      <!-- grade -->
      <g class="grid">
        <line v-for="t in xTicks" :key="`gx${t}`" :x1="sx(t)" :x2="sx(t)" :y1="M.top" :y2="M.top + ih" />
        <line v-for="t in yTicks" :key="`gy${t}`" :x1="M.left" :x2="M.left + iw" :y1="sy(t)" :y2="sy(t)" />
      </g>

      <!-- eixos -->
      <g class="axis">
        <line :x1="M.left" :x2="M.left + iw" :y1="M.top + ih" :y2="M.top + ih" />
        <line :x1="M.left" :x2="M.left" :y1="M.top" :y2="M.top + ih" />
        <text v-for="t in xTicks" :key="`tx${t}`" :x="sx(t)" :y="M.top + ih + 16" text-anchor="middle">
          {{ fmt(t, def.x.step < 1 ? 1 : 0) }}
        </text>
        <text v-for="t in yTicks" :key="`ty${t}`" :x="M.left - 8" :y="sy(t) + 4" text-anchor="end">
          {{ fmt(t, 1) }}
        </text>
        <text class="title" :x="M.left + iw / 2" :y="H - 6" text-anchor="middle">
          {{ def.x.label }} ({{ def.x.unit }})
        </text>
        <text class="title" :transform="`translate(14 ${M.top + ih / 2}) rotate(-90)`" text-anchor="middle">
          {{ def.y.label }} ({{ def.y.unit }})
        </text>
      </g>

      <g clip-path="url(#plot-area)">
        <!-- curvas de modelo -->
        <g class="models">
          <path v-for="c in curves" :key="c.id" :d="c.d" :stroke-dasharray="c.dash">
            <title>{{ c.label }}: {{ c.note }}</title>
          </path>
        </g>

        <!-- mira do selecionado -->
        <g v-if="selected" class="crosshair">
          <line :x1="M.left" :x2="selected.cx" :y1="selected.cy" :y2="selected.cy" />
          <line :x1="selected.cx" :x2="selected.cx" :y1="selected.cy" :y2="M.top + ih" />
        </g>

        <!-- pontos -->
        <g class="points">
          <circle
            v-for="p in drawOrder"
            :key="p.r.id"
            :cx="p.cx"
            :cy="p.cy"
            :r="p.r.origin === 'measured' ? 3.6 : 3.2"
            :fill="p.r.origin === 'measured' ? `var(--litho-${p.r.lithology})` : 'var(--bg-surface)'"
            :stroke="`var(--litho-${p.r.lithology})`"
            :stroke-width="p.r.origin === 'measured' ? 0.8 : 1.6"
            :class="{ dim: selected && selected.r.id !== p.r.id, hover: p.r.id === hoveredId }"
            @mouseenter="emit('hover', p.r.id)"
            @click="emit('select', p.r.id)"
          />
        </g>

        <g v-if="selected" class="selected">
          <circle :cx="selected.cx" :cy="selected.cy" r="9" class="halo" />
          <circle
            :cx="selected.cx"
            :cy="selected.cy"
            r="5"
            :fill="selected.r.origin === 'measured' ? `var(--litho-${selected.r.lithology})` : 'var(--bg-surface)'"
            :stroke="selected.r.origin === 'measured' ? 'var(--bg-surface)' : `var(--litho-${selected.r.lithology})`"
            stroke-width="2"
          />
        </g>
      </g>

      <!-- rótulos das curvas, fora do recorte para não cortar o texto -->
      <g class="model-labels">
        <text v-for="l in labels" :key="`l${l.id}`" :x="l.x" :y="l.y" text-anchor="end">{{ l.text }}</text>
      </g>

      <!-- valores do selecionado nos eixos -->
      <g v-if="selected" class="axis-values">
        <rect :x="selected.cx - 22" :y="M.top + ih + 3" width="44" height="18" rx="3" />
        <text :x="selected.cx" :y="M.top + ih + 16" text-anchor="middle">{{ fmt(selected.x, def.x.digits) }}</text>
        <rect :x="M.left - 50" :y="selected.cy - 9" width="46" height="18" rx="3" />
        <text :x="M.left - 27" :y="selected.cy + 4" text-anchor="middle">{{ fmt(selected.y, def.y.digits) }}</text>
      </g>
    </svg>

    <div v-if="tooltip" class="tooltip" :style="{ left: `${tooltip.left}px`, top: `${tooltip.top}px` }">
      <strong>{{ tooltip.p.r.label }}</strong>
      <span class="t-litho">{{ lithologyLabel(tooltip.p.r.lithology) }}, {{ ORIGIN_LABEL[tooltip.p.r.origin].toLowerCase() }}</span>
      <dl>
        <dt>{{ def.x.label }}</dt>
        <dd>{{ fmt(tooltip.p.x, def.x.digits) }} {{ def.x.unit }}</dd>
        <dt>{{ def.y.label }}</dt>
        <dd>{{ fmt(tooltip.p.y, def.y.digits) }} {{ def.y.unit }}</dd>
      </dl>
    </div>
  </div>
</template>

<style scoped>
.plot {
  position: relative;
  width: 100%;
  height: 100%;
  min-height: 240px;
}
svg {
  display: block;
  font-family: var(--font-ui);
}
.grid line {
  stroke: var(--plot-grid);
  stroke-width: 1;
}
.axis line {
  stroke: var(--plot-axis);
}
.axis text {
  font-size: 11px;
  fill: var(--text-muted);
}
.axis .title {
  font-size: 12px;
  font-weight: 600;
  fill: var(--text-secondary);
}
.models path {
  fill: none;
  stroke: var(--plot-model);
  stroke-width: 1.4;
  opacity: 0.75;
}
.model-labels text {
  font-size: 11px;
  font-weight: 600;
  fill: var(--plot-model);
  paint-order: stroke;
  stroke: var(--bg-surface);
  stroke-width: 4px;
  stroke-linejoin: round;
}
.points circle {
  cursor: pointer;
  transition: opacity 120ms;
}
.points circle.dim {
  opacity: 0.55;
}
.points circle.hover {
  stroke: var(--text-primary);
  stroke-width: 1.6;
  opacity: 1;
}
.crosshair line {
  stroke: var(--bg-accent);
  stroke-dasharray: 3 3;
  stroke-width: 1;
}
.halo {
  fill: none;
  stroke: var(--bg-accent);
  stroke-width: 2;
}
.axis-values rect {
  fill: var(--bg-accent);
}
.axis-values text {
  fill: var(--text-inverse);
  font-size: 11px;
  font-weight: 600;
}
.tooltip {
  position: absolute;
  width: 220px;
  padding: var(--space-8) var(--space-12);
  background: var(--bg-inverse);
  color: var(--text-inverse);
  border-radius: var(--radius-md);
  box-shadow: var(--shadow-float);
  pointer-events: none;
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  font: var(--text-caption);
}
.tooltip strong {
  font: var(--text-ui-strong);
}
.t-litho {
  color: #b9c6cc;
}
dl {
  display: grid;
  grid-template-columns: 1fr auto;
  gap: 0 var(--space-12);
  margin: var(--space-4) 0 0;
}
dd {
  margin: 0;
  text-align: right;
  font-weight: 600;
}
</style>
