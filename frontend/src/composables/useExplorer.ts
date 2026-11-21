import { computed, reactive, ref } from 'vue'
import { RECORDS } from '@/api/mock'
import { api } from '@/api/client'
import type { Filters, SampleRecord } from '@/api/types'
import type { AxisPreset } from '@/components/CrossPlot.vue'

export const DEFAULT_FILTERS: Filters = {
  lithologies: ['sandstone', 'shaly-sand', 'unconsolidated', 'siltstone', 'shale'],
  origins: ['measured', 'cited'],
  statuses: ['ok', 'warn', 'pending', 'error'],
  fluids: ['brine', 'oil', 'gas', 'dry', 'unknown'],
  methods: ['log', 'core', 'model-calibration'],
  porosity: [0, 40],
  peff: [0, 60],
  includeMissingPeff: true,
}

const clone = (f: Filters): Filters => JSON.parse(JSON.stringify(f))

/* Estado compartilhado do Explorar: sobrevive à troca de rota. */
const filters = reactive<Filters>(clone(DEFAULT_FILTERS))
const query = ref('')
const axes = ref<AxisPreset>('vp-phi')
const selectedId = ref<string | null>('paiva-t14-ro20')
const hoveredId = ref<string | null>(null)
const loading = ref(false)
const records = ref<SampleRecord[]>(RECORDS)

function matches(r: SampleRecord, f: Filters): boolean {
  if (!f.lithologies.includes(r.lithology)) return false
  if (!f.origins.includes(r.origin)) return false
  if (!f.statuses.includes(r.status)) return false
  if (!f.fluids.includes(r.fluid)) return false
  if (!f.methods.includes(r.method)) return false
  if (r.porosity !== null) {
    const p = r.porosity * 100
    if (p < f.porosity[0] || p > f.porosity[1]) return false
  }
  if (r.peff === null) return f.includeMissingPeff
  return r.peff >= f.peff[0] && r.peff <= f.peff[1]
}

export function useExplorer() {
  const filtered = computed(() => records.value.filter((r) => matches(r, filters)))
  const selected = computed(() => records.value.find((r) => r.id === selectedId.value) ?? null)

  const activeFilterCount = computed(() => {
    let n = 0
    const d = DEFAULT_FILTERS
    if (filters.lithologies.length !== d.lithologies.length) n++
    if (filters.origins.length !== d.origins.length) n++
    if (filters.statuses.length !== d.statuses.length) n++
    if (filters.fluids.length !== d.fluids.length) n++
    if (filters.methods.length !== d.methods.length) n++
    if (filters.porosity[0] !== d.porosity[0] || filters.porosity[1] !== d.porosity[1]) n++
    if (filters.peff[0] !== d.peff[0] || filters.peff[1] !== d.peff[1] || !filters.includeMissingPeff) n++
    return n
  })

  function resetFilters() {
    Object.assign(filters, clone(DEFAULT_FILTERS))
  }

  async function runQuery(q: string) {
    query.value = q
    loading.value = true
    try {
      records.value = await api.searchRecords(q)
    } finally {
      loading.value = false
    }
  }

  return { filters, query, axes, selectedId, hoveredId, loading, records, filtered, selected, activeFilterCount, resetFilters, runQuery }
}
