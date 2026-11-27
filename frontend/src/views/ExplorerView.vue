<script setup lang="ts">
import { computed, ref } from 'vue'
import type { Fluid, Lithology, Method, Origin, ValidationStatus } from '@/api/types'
import { FLUID_LABEL, LITHOLOGIES, METHOD_LABEL, ORIGIN_LABEL, STATUS_LABEL, lithologyLabel } from '@/api/vocab'
import { DEFAULT_FILTERS, useExplorer } from '@/composables/useExplorer'
import { useToast } from '@/composables/useToast'
import AppIcon from '@/components/AppIcon.vue'
import BaseButton from '@/components/BaseButton.vue'
import BaseDialog from '@/components/BaseDialog.vue'
import CheckRow from '@/components/CheckRow.vue'
import CrossPlot, { PRESETS, valueOf, type AxisPreset } from '@/components/CrossPlot.vue'
import EmptyState from '@/components/EmptyState.vue'
import FilterGroup from '@/components/FilterGroup.vue'
import LithoSwatch from '@/components/LithoSwatch.vue'
import OriginMark from '@/components/OriginMark.vue'
import ProvenancePanel from '@/components/ProvenancePanel.vue'
import RangeField from '@/components/RangeField.vue'
import RecordsTable from '@/components/RecordsTable.vue'
import SegmentedControl from '@/components/SegmentedControl.vue'
import StatusBadge from '@/components/StatusBadge.vue'
import ViewHeader from '@/components/ViewHeader.vue'

const ex = useExplorer()
const { filters } = ex
const { push } = useToast()

/* ---------- busca semântica ---------- */
const draft = ref(ex.query.value)
const interpreted = ref<string[]>([])

/**
 * Interpretação local e ingênua da pergunta, só para a demonstração.
 * No produto, o backend devolve os filtros inferidos junto com os resultados.
 */
async function submitQuery() {
  const q = draft.value.toLowerCase()
  const chips: string[] = []
  const lith: Lithology[] = []
  if (/arenito|areia|sand/.test(q)) lith.push('sandstone', 'shaly-sand')
  if (/friáve|inconsolid|unconsol/.test(q)) lith.push('unconsolidated')
  if (/folhelho|shale/.test(q)) lith.push('shale')
  if (/siltito|silt/.test(q)) lith.push('siltstone')
  if (lith.length) {
    filters.lithologies = [...new Set(lith)]
    chips.push(filters.lithologies.map(lithologyLabel).join(', '))
  }
  const fl: Fluid[] = []
  if (/salmoura|água|brine/.test(q)) fl.push('brine')
  if (/óleo|oil/.test(q)) fl.push('oil')
  if (/gás|gas/.test(q)) fl.push('gas')
  if (fl.length) {
    filters.fluids = fl
    chips.push(`Fluido: ${fl.map((f) => FLUID_LABEL[f].toLowerCase()).join(', ')}`)
  }
  const m = q.match(/(\d+)\s*(?:[–-]|a)\s*(\d+)\s*%/)
  if (m) {
    filters.porosity = [Number(m[1]), Number(m[2])]
    chips.push(`φ de ${m[1]} a ${m[2]} %`)
  }
  interpreted.value = chips
  await ex.runQuery(draft.value)
}

/* ---------- filtros ---------- */
function toggle<T>(list: T[], v: T): T[] {
  return list.includes(v) ? list.filter((x) => x !== v) : [...list, v]
}
const countBy = <K extends string>(key: 'lithology' | 'origin' | 'status' | 'fluid' | 'method', v: K) =>
  ex.records.value.filter((r) => r[key] === v).length

const porosities = computed(() => ex.records.value.filter((r) => r.porosity !== null).map((r) => r.porosity! * 100))
const peffs = computed(() => ex.records.value.filter((r) => r.peff !== null).map((r) => r.peff!))

const same = (a: unknown[], b: unknown[]) => a.length === b.length
const ORIGINS: Origin[] = ['measured', 'cited']
const STATUSES: ValidationStatus[] = ['ok', 'warn', 'pending', 'error']
const FLUIDS: Fluid[] = ['brine', 'oil', 'gas', 'unknown']
const METHODS: Method[] = ['core', 'log', 'model-calibration']

/* ---------- gráfico ---------- */
const hiddenModels = ref<string[]>([])
const preset = computed(() => PRESETS[ex.axes.value])
const presetOptions = (Object.keys(PRESETS) as AxisPreset[]).map((k) => ({ value: k, label: PRESETS[k].label }))
const plotted = computed(() =>
  ex.filtered.value.filter((r) => valueOf(r, preset.value.x) !== null && valueOf(r, preset.value.y) !== null),
)
const notPlotted = computed(() => ex.filtered.value.length - plotted.value.length)
const selectedOffPlot = computed(() => {
  const s = ex.selected.value
  return !!s && (valueOf(s, preset.value.x) === null || valueOf(s, preset.value.y) === null)
})
/** Sugere um par de eixos em que o registro selecionado aparece. */
const fittingPreset = computed<AxisPreset | null>(() => {
  const s = ex.selected.value
  if (!s) return null
  return (
    (Object.keys(PRESETS) as AxisPreset[]).find(
      (k) => valueOf(s, PRESETS[k].x) !== null && valueOf(s, PRESETS[k].y) !== null,
    ) ?? null
  )
})
const visibleLithos = computed(() => LITHOLOGIES.filter((l) => filters.lithologies.includes(l.key)))

/* ---------- diálogos ---------- */
const exportOpen = ref(false)
const exportFormat = ref<'csv' | 'json'>('csv')
const exportSnippet = ref(true)
const exportDemo = ref(false)
const exportCount = computed(() => ex.filtered.value.filter((r) => exportDemo.value || !r.demo).length)
function doExport() {
  exportOpen.value = false
  push(`${exportCount.value} registros exportados em ${exportFormat.value.toUpperCase()}`, 'ok')
}

const reportOpen = ref(false)
const reportField = ref('vp')
const reportNote = ref('')
function sendReport() {
  reportOpen.value = false
  reportNote.value = ''
  push('Registro enviado para a fila de revisão', 'ok')
}
</script>

<template>
  <ViewHeader title="RockPhys Atlas" subtitle="Registros extraídos, com origem por valor">
    <form class="query" role="search" @submit.prevent="submitQuery">
      <label class="q-field">
        <AppIcon name="search" :size="16" />
        <span class="sr-only">Pergunta</span>
        <input v-model="draft" type="search" placeholder="Descreva a rocha e as condições, por exemplo: arenito friável saturado com salmoura, φ 20–30 %" />
        <BaseButton type="submit" variant="primary" size="sm" :disabled="ex.loading.value">Buscar</BaseButton>
      </label>
      <div v-if="interpreted.length" class="interp">
        <span class="muted">Interpretado como</span>
        <span v-for="c in interpreted" :key="c" class="chip">{{ c }}</span>
      </div>
    </form>
    <template #actions>
      <BaseButton icon="download" @click="exportOpen = true">Exportar</BaseButton>
    </template>
  </ViewHeader>

  <div class="layout">
    <!-- FILTROS -->
    <aside class="filters scroll" aria-label="Filtros">
      <div class="f-head">
        <h2>Filtros</h2>
        <button v-if="ex.activeFilterCount.value" class="clear" @click="ex.resetFilters()">
          Limpar {{ ex.activeFilterCount.value }}
        </button>
      </div>

      <FilterGroup
        title="Litologia"
        :modified="!same(filters.lithologies, DEFAULT_FILTERS.lithologies)"
        @reset="filters.lithologies = [...DEFAULT_FILTERS.lithologies]"
      >
        <CheckRow
          v-for="l in LITHOLOGIES"
          :key="l.key"
          :label="l.label"
          :checked="filters.lithologies.includes(l.key)"
          :count="countBy('lithology', l.key)"
          :disabled="!l.inScope"
          :note="l.inScope ? undefined : 'fora do MVP'"
          @toggle="filters.lithologies = toggle(filters.lithologies, l.key)"
        >
          <template #marker><LithoSwatch :lithology="l.key" /></template>
        </CheckRow>
      </FilterGroup>

      <FilterGroup
        title="Porosidade"
        :modified="filters.porosity[0] !== 0 || filters.porosity[1] !== 40"
        @reset="filters.porosity = [0, 40]"
      >
        <RangeField v-model="filters.porosity" :min="0" :max="40" unit="%" label="Porosidade" :values="porosities" />
      </FilterGroup>

      <FilterGroup
        title="Pressão efetiva"
        :modified="filters.peff[0] !== 0 || filters.peff[1] !== 60 || !filters.includeMissingPeff"
        @reset="(filters.peff = [0, 60]), (filters.includeMissingPeff = true)"
      >
        <RangeField v-model="filters.peff" :min="0" :max="60" unit="MPa" label="Pressão efetiva" :values="peffs" :bins="12" />
        <CheckRow
          label="Incluir sem pressão informada"
          :checked="filters.includeMissingPeff"
          :count="ex.records.value.filter((r) => r.peff === null).length"
          @toggle="filters.includeMissingPeff = !filters.includeMissingPeff"
        />
      </FilterGroup>

      <FilterGroup title="Origem do valor" :modified="!same(filters.origins, ORIGINS)" @reset="filters.origins = [...ORIGINS]">
        <CheckRow
          v-for="o in ORIGINS"
          :key="o"
          :label="ORIGIN_LABEL[o]"
          :checked="filters.origins.includes(o)"
          :count="countBy('origin', o)"
          @toggle="filters.origins = toggle(filters.origins, o)"
        >
          <template #marker><OriginMark :origin="o" :show-label="false" color="var(--text-secondary)" /></template>
        </CheckRow>
      </FilterGroup>

      <FilterGroup title="Validação" :modified="!same(filters.statuses, STATUSES)" @reset="filters.statuses = [...STATUSES]">
        <CheckRow
          v-for="s in STATUSES"
          :key="s"
          :label="STATUS_LABEL[s]"
          :checked="filters.statuses.includes(s)"
          :count="countBy('status', s)"
          @toggle="filters.statuses = toggle(filters.statuses, s)"
        >
          <template #marker><StatusBadge :status="s" compact /></template>
        </CheckRow>
      </FilterGroup>

      <FilterGroup title="Fluido" :open="false" :modified="filters.fluids.length !== DEFAULT_FILTERS.fluids.length" @reset="filters.fluids = [...DEFAULT_FILTERS.fluids]">
        <CheckRow
          v-for="f in FLUIDS"
          :key="f"
          :label="FLUID_LABEL[f]"
          :checked="filters.fluids.includes(f)"
          :count="countBy('fluid', f)"
          @toggle="filters.fluids = toggle(filters.fluids, f)"
        />
      </FilterGroup>

      <FilterGroup title="Método" :open="false" :modified="!same(filters.methods, METHODS)" @reset="filters.methods = [...METHODS]">
        <CheckRow
          v-for="m in METHODS"
          :key="m"
          :label="METHOD_LABEL[m]"
          :checked="filters.methods.includes(m)"
          :count="countBy('method', m)"
          @toggle="filters.methods = toggle(filters.methods, m)"
        />
      </FilterGroup>
    </aside>

    <!-- CENTRO -->
    <section class="center" aria-label="Resultados">
      <div class="plot-card">
        <div class="toolbar">
          <SegmentedControl v-model="ex.axes.value" :options="presetOptions" label="Eixos do gráfico" />
          <ul class="legend" aria-label="Legenda">
            <li v-for="l in visibleLithos" :key="l.key">
              <LithoSwatch :lithology="l.key" :size="10" />{{ l.label }}
            </li>
            <li class="sep" aria-hidden="true" />
            <li><OriginMark origin="measured" color="var(--text-secondary)" /></li>
            <li><OriginMark origin="cited" color="var(--text-secondary)" /></li>
          </ul>
        </div>

        <div class="plot-area">
          <CrossPlot
            v-if="plotted.length"
            :records="ex.filtered.value"
            :preset="ex.axes.value"
            :selected-id="ex.selectedId.value"
            :hovered-id="ex.hoveredId.value"
            :hidden-models="hiddenModels"
            @select="ex.selectedId.value = $event"
            @hover="ex.hoveredId.value = $event"
          />
          <EmptyState v-else-if="!ex.loading.value" icon="explore" title="Nenhum registro com esses filtros">
            Amplie a faixa de porosidade ou inclua registros sem pressão efetiva informada.
            <template #actions>
              <BaseButton icon="reset" @click="ex.resetFilters()">Limpar filtros</BaseButton>
            </template>
          </EmptyState>
          <div v-if="ex.loading.value" class="loading" role="status">
            <span class="bar" />
            Buscando registros relacionados à pergunta
          </div>
        </div>

        <footer class="plot-foot">
          <div class="models">
            <span class="muted">Modelos</span>
            <label v-for="m in preset.models" :key="m.id" class="model" :title="m.note">
              <input
                type="checkbox"
                :checked="!hiddenModels.includes(m.id)"
                @change="hiddenModels = toggle(hiddenModels, m.id)"
              />
              <svg width="22" height="8" aria-hidden="true">
                <line x1="1" x2="21" y1="4" y2="4" stroke="var(--plot-model)" stroke-width="1.6" :stroke-dasharray="m.dash" />
              </svg>
              {{ m.label }}
            </label>
          </div>
          <p v-if="selectedOffPlot && fittingPreset" class="off-plot">
            O registro selecionado não tem {{ preset.x.key === 'porosity' ? 'φ' : preset.x.label }} ou {{ preset.y.label }}.
            <button @click="ex.axes.value = fittingPreset!">Ver em {{ PRESETS[fittingPreset].label }}</button>
          </p>
          <p v-else-if="notPlotted" class="muted">{{ notPlotted }} registros sem {{ preset.x.label }} ou {{ preset.y.label }} ficam só na tabela.</p>
        </footer>
      </div>

      <div class="table-card">
        <div class="table-head">
          <h2>
            {{ ex.filtered.value.length }} registros
            <span class="muted">de {{ ex.records.value.length }}</span>
          </h2>
          <span class="muted">Valores do corpus aparecem antes dos sintéticos</span>
        </div>
        <div class="table-body">
          <RecordsTable
            v-if="ex.filtered.value.length"
            :records="ex.filtered.value"
            :selected-id="ex.selectedId.value"
            :hovered-id="ex.hoveredId.value"
            @select="ex.selectedId.value = $event"
            @hover="ex.hoveredId.value = $event"
          />
          <div v-else class="table-empty muted">A tabela fica vazia enquanto nenhum registro passa pelos filtros.</div>
        </div>
      </div>
    </section>

    <!-- INSPETOR -->
    <ProvenancePanel
      v-if="ex.selected.value"
      class="inspector"
      :record="ex.selected.value"
      @close="ex.selectedId.value = null"
      @report="reportOpen = true"
    />
    <aside v-else class="inspector inspector-empty">
      <EmptyState icon="file" title="Selecione um registro">
        Clique em um ponto do gráfico ou em uma linha da tabela para ver o trecho de origem, as condições e a validação.
      </EmptyState>
    </aside>
  </div>

  <BaseDialog
    :open="exportOpen"
    title="Exportar registros"
    description="O arquivo leva a proveniência de cada valor: documento, página e chunk."
    @close="exportOpen = false"
  >
    <fieldset class="fs">
      <legend>Formato</legend>
      <SegmentedControl
        v-model="exportFormat"
        :options="[
          { value: 'csv', label: 'CSV' },
          { value: 'json', label: 'JSON' },
        ]"
        label="Formato"
      />
    </fieldset>
    <fieldset class="fs">
      <legend>Incluir</legend>
      <CheckRow label="Trecho de origem de cada valor" :checked="exportSnippet" @toggle="exportSnippet = !exportSnippet" />
      <CheckRow
        label="Registros sintéticos de demonstração"
        :checked="exportDemo"
        :count="ex.filtered.value.filter((r) => r.demo).length"
        @toggle="exportDemo = !exportDemo"
      />
    </fieldset>
    <p class="export-sum">
      {{ exportCount }} registros com os filtros atuais. Colunas: litologia, φ, Vp, Vs, ρ, condições, origem, validação,
      doc_id, página, chunk_id{{ exportSnippet ? ', trecho' : '' }}.
    </p>
    <template #footer>
      <BaseButton variant="ghost" @click="exportOpen = false">Cancelar</BaseButton>
      <BaseButton variant="primary" icon="download" :disabled="!exportCount" @click="doExport">
        Exportar {{ exportFormat.toUpperCase() }}
      </BaseButton>
    </template>
  </BaseDialog>

  <BaseDialog
    :open="reportOpen"
    title="Reportar erro de extração"
    description="O registro vai para a fila de revisão com a sua nota."
    @close="reportOpen = false"
  >
    <label class="field">
      <span>Campo com problema</span>
      <select v-model="reportField">
        <option value="vp">Vp</option>
        <option value="vs">Vs</option>
        <option value="rho">Densidade</option>
        <option value="porosity">Porosidade</option>
        <option value="origin">Origem (medido ou citado)</option>
        <option value="litho">Litologia</option>
      </select>
    </label>
    <label class="field">
      <span>O que está errado</span>
      <textarea v-model="reportNote" rows="4" placeholder="Por exemplo: o valor está em m/s, não em km/s" />
    </label>
    <template #footer>
      <BaseButton variant="ghost" @click="reportOpen = false">Cancelar</BaseButton>
      <BaseButton variant="primary" icon="flag" :disabled="!reportNote.trim()" @click="sendReport">Enviar para revisão</BaseButton>
    </template>
  </BaseDialog>

  <span class="sr-only" aria-live="polite">{{ ex.loading.value ? 'Carregando' : `${ex.filtered.value.length} registros` }}</span>
</template>

<style scoped>
/* ---------- cabeçalho ---------- */
.query {
  display: flex;
  flex-direction: column;
  gap: var(--space-6);
  max-width: 760px;
}
.q-field {
  display: flex;
  align-items: center;
  gap: var(--space-8);
  height: 36px;
  padding: 0 var(--space-4) 0 var(--space-12);
  border: 1px solid var(--border-strong);
  border-radius: var(--radius-md);
  background: var(--bg-surface);
  color: var(--text-muted);
}
.q-field:focus-within {
  border-color: var(--border-focus);
  box-shadow: 0 0 0 3px var(--bg-accent-weak);
}
.q-field input {
  flex: 1;
  min-width: 0;
  border: 0;
  outline: none;
  background: none;
  font: var(--text-body);
  color: var(--text-primary);
}
.interp {
  display: flex;
  align-items: center;
  gap: var(--space-6);
  flex-wrap: wrap;
  font: var(--text-caption);
}
.chip {
  height: 20px;
  padding: 0 var(--space-6);
  display: inline-flex;
  align-items: center;
  border-radius: var(--radius-sm);
  background: var(--bg-accent-weak);
  color: var(--text-accent);
  font: var(--text-caption-strong);
}

/* ---------- layout ---------- */
.layout {
  flex: 1;
  min-height: 0;
  display: grid;
  grid-template-columns: var(--filters-width) minmax(0, 1fr) var(--inspector-width);
}
.filters {
  background: var(--bg-surface);
  border-right: 1px solid var(--border-default);
}
.f-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: var(--space-12) var(--space-16) var(--space-4);
}
.f-head h2 {
  font: var(--text-heading);
}
.clear {
  border: 0;
  background: none;
  color: var(--text-accent);
  font: var(--text-caption-strong);
}

.center {
  min-width: 0;
  min-height: 0;
  display: grid;
  grid-template-rows: minmax(300px, 56%) minmax(0, 1fr);
  gap: var(--space-12);
  padding: var(--space-12);
}
.plot-card,
.table-card {
  min-width: 0;
  min-height: 0;
  overflow: hidden;
  display: flex;
  flex-direction: column;
  background: var(--bg-surface);
  border: 1px solid var(--border-default);
  border-radius: var(--radius-md);
}
.toolbar {
  display: flex;
  align-items: center;
  gap: var(--space-16);
  padding: var(--space-8) var(--space-12);
  border-bottom: 1px solid var(--border-subtle);
}
.legend {
  list-style: none;
  margin: 0 0 0 auto;
  padding: 0;
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: var(--space-4) var(--space-12);
  font: var(--text-caption);
  color: var(--text-secondary);
}
.legend li {
  display: inline-flex;
  align-items: center;
  gap: var(--space-6);
}
.legend .sep {
  width: 1px;
  height: 14px;
  background: var(--border-default);
}
.plot-area {
  position: relative;
  flex: 1;
  min-height: 0;
  padding: var(--space-4) var(--space-8) 0 0;
}
.loading {
  position: absolute;
  inset: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: var(--space-12);
  background: rgb(255 255 255 / 0.78);
  color: var(--text-secondary);
  font: var(--text-ui);
}
.bar {
  width: 160px;
  height: 3px;
  border-radius: 2px;
  background: linear-gradient(90deg, var(--bg-accent) 0 30%, var(--border-default) 30%);
  background-size: 200% 100%;
  animation: slide 900ms linear infinite;
}
@keyframes slide {
  from {
    background-position: 100% 0;
  }
  to {
    background-position: -100% 0;
  }
}
.plot-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-16);
  min-height: 36px;
  padding: var(--space-6) var(--space-12);
  border-top: 1px solid var(--border-subtle);
  font: var(--text-caption);
}
.models {
  display: flex;
  align-items: center;
  gap: var(--space-12);
  flex-wrap: wrap;
}
.model {
  display: inline-flex;
  align-items: center;
  gap: var(--space-6);
  color: var(--text-secondary);
  cursor: pointer;
}
.model input {
  margin: 0;
  accent-color: var(--bg-accent);
}
.off-plot {
  color: var(--text-secondary);
}
.off-plot button {
  border: 0;
  background: none;
  padding: 0 0 0 var(--space-4);
  font: var(--text-caption-strong);
  color: var(--text-accent);
}

.table-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  padding: var(--space-8) var(--space-12);
  font: var(--text-caption);
}
.table-head h2 {
  font: var(--text-heading);
}
.table-head h2 .muted {
  font: var(--text-ui);
}
.table-body {
  flex: 1;
  min-height: 0;
  border-top: 1px solid var(--border-subtle);
}
.table-empty {
  padding: var(--space-16);
}

.inspector {
  position: relative;
  z-index: 1;
  min-width: 0;
  min-height: 0;
}
.inspector-empty {
  background: var(--bg-surface);
  border-left: 1px solid var(--border-default);
  padding-top: var(--space-24);
}

/* ---------- diálogos ---------- */
.fs {
  border: 0;
  padding: 0;
  margin: 0 0 var(--space-16);
  display: flex;
  flex-direction: column;
  gap: var(--space-6);
  align-items: flex-start;
}
.fs legend {
  font: var(--text-caption-strong);
  color: var(--text-secondary);
  padding: 0;
  margin-bottom: var(--space-6);
}
.fs :deep(.row) {
  align-self: stretch;
}
.export-sum {
  font: var(--text-caption);
  color: var(--text-secondary);
  padding: var(--space-8) var(--space-12);
  background: var(--bg-sunken);
  border-radius: var(--radius-sm);
}
.field {
  display: flex;
  flex-direction: column;
  gap: var(--space-6);
  margin-bottom: var(--space-12);
  font: var(--text-caption-strong);
  color: var(--text-secondary);
}
.field select,
.field textarea {
  font: var(--text-body);
  color: var(--text-primary);
  border: 1px solid var(--border-default);
  border-radius: var(--radius-sm);
  padding: var(--space-6) var(--space-8);
  background: var(--bg-surface);
}
.field select {
  height: 32px;
}
.field textarea {
  resize: vertical;
}
.field select:focus,
.field textarea:focus {
  outline: none;
  border-color: var(--border-focus);
  box-shadow: 0 0 0 2px var(--bg-accent-weak);
}

@media (max-width: 1360px) {
  .layout {
    grid-template-columns: 248px minmax(0, 1fr) 340px;
  }
}
</style>
