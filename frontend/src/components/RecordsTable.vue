<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import type { SampleRecord } from '@/api/types'
import { docById } from '@/api/mock'
import { FLUID_LABEL, fmt, fmtProp, lithologyLabel } from '@/api/vocab'
import LithoSwatch from './LithoSwatch.vue'
import OriginMark from './OriginMark.vue'
import StatusBadge from './StatusBadge.vue'
import AppIcon from './AppIcon.vue'

const props = defineProps<{ records: SampleRecord[]; selectedId: string | null; hoveredId: string | null }>()
const emit = defineEmits<{ select: [string]; hover: [string | null] }>()

type Col = { key: string; label: string; unit?: string; num?: boolean; width?: string; sortable?: boolean }
const COLS: Col[] = [
  { key: 'label', label: 'Amostra ou intervalo', width: '196px', sortable: true },
  { key: 'lithology', label: 'Litologia', width: '150px', sortable: true },
  { key: 'porosity', label: 'φ', unit: '%', num: true, width: '64px', sortable: true },
  { key: 'vp', label: 'Vp', unit: 'km/s', num: true, width: '72px', sortable: true },
  { key: 'vs', label: 'Vs', unit: 'km/s', num: true, width: '72px', sortable: true },
  { key: 'rho', label: 'ρ', unit: 'g/cm³', num: true, width: '72px', sortable: true },
  { key: 'peff', label: 'σ′ef', unit: 'MPa', num: true, width: '64px', sortable: true },
  { key: 'fluid', label: 'Fluido', width: '104px', sortable: true },
  { key: 'origin', label: 'Origem', width: '88px', sortable: true },
  { key: 'status', label: 'Validação', width: '116px', sortable: true },
  { key: 'source', label: 'Fonte' },
]

const sortKey = ref<string>('status')
const sortDir = ref<1 | -1>(1)
const STATUS_ORDER = { error: 0, warn: 1, pending: 2, ok: 3 }

const rows = computed(() => {
  const k = sortKey.value
  const val = (r: SampleRecord): string | number => {
    if (k === 'status') return STATUS_ORDER[r.status]
    const v = (r as unknown as Record<string, unknown>)[k]
    if (v === null || v === undefined) return sortDir.value === 1 ? Infinity : -Infinity
    return typeof v === 'number' ? v : String(v)
  }
  // Registros reais primeiro; dentro de cada grupo, pela coluna escolhida.
  return [...props.records].sort((a, b) => {
    if (a.demo !== b.demo) return a.demo ? 1 : -1
    const va = val(a)
    const vb = val(b)
    return (va < vb ? -1 : va > vb ? 1 : 0) * sortDir.value
  })
})

function sortBy(c: Col) {
  if (!c.sortable) return
  if (sortKey.value === c.key) sortDir.value = sortDir.value === 1 ? -1 : 1
  else {
    sortKey.value = c.key
    sortDir.value = 1
  }
}

const body = ref<HTMLElement | null>(null)
function onKey(e: KeyboardEvent, i: number) {
  if (e.key !== 'ArrowDown' && e.key !== 'ArrowUp') return
  e.preventDefault()
  const next = rows.value[i + (e.key === 'ArrowDown' ? 1 : -1)]
  if (!next) return
  emit('select', next.id)
  nextTick(() => body.value?.querySelector<HTMLElement>(`[data-id="${next.id}"]`)?.focus())
}

watch(
  () => props.selectedId,
  (id) => {
    if (!id) return
    nextTick(() => body.value?.querySelector<HTMLElement>(`[data-id="${id}"]`)?.scrollIntoView({ block: 'nearest' }))
  },
)

const shortSource = (r: SampleRecord) => {
  if (r.demo) return 'Demonstração'
  const d = docById(r.provenance.docId)
  const first = d.authors[0].split(' ').pop()
  return `${first}${d.authors.length > 1 ? ' et al.' : ''} (${d.year}), p. ${r.provenance.page}`
}
</script>

<template>
  <div class="wrap scroll">
    <table>
      <colgroup>
        <col v-for="c in COLS" :key="c.key" :style="{ width: c.width }" />
      </colgroup>
      <thead>
        <tr>
          <th
            v-for="c in COLS"
            :key="c.key"
            :class="{ num: c.num }"
            :aria-sort="sortKey === c.key ? (sortDir === 1 ? 'ascending' : 'descending') : undefined"
          >
            <button v-if="c.sortable" class="th-btn" @click="sortBy(c)">
              <span>{{ c.label }}</span>
              <span v-if="c.unit" class="unit">{{ c.unit }}</span>
              <AppIcon v-if="sortKey === c.key" name="chevron-down" :size="12" :class="{ flip: sortDir === -1 }" />
            </button>
            <span v-else class="th-btn static">{{ c.label }}</span>
          </th>
        </tr>
      </thead>
      <tbody ref="body">
        <tr
          v-for="(r, i) in rows"
          :key="r.id"
          :data-id="r.id"
          tabindex="0"
          :aria-selected="r.id === selectedId"
          :class="{ selected: r.id === selectedId, hover: r.id === hoveredId, demo: r.demo }"
          @click="emit('select', r.id)"
          @keydown.enter="emit('select', r.id)"
          @keydown="onKey($event, i)"
          @mouseenter="emit('hover', r.id)"
          @mouseleave="emit('hover', null)"
        >
          <td class="label">{{ r.label }}</td>
          <td>
            <span class="litho">
              <LithoSwatch :lithology="r.lithology" :size="12" />
              {{ lithologyLabel(r.lithology) }}
            </span>
          </td>
          <td class="num">{{ fmtProp('porosity', r.porosity) }}</td>
          <td class="num">{{ fmtProp('vp', r.vp) }}</td>
          <td class="num">{{ fmtProp('vs', r.vs) }}</td>
          <td class="num">{{ fmtProp('rho', r.rho) }}</td>
          <td class="num">{{ r.peff === null ? '—' : fmt(r.peff, 0) }}</td>
          <td>{{ FLUID_LABEL[r.fluid] }}</td>
          <td><OriginMark :origin="r.origin" :color="`var(--litho-${r.lithology})`" /></td>
          <td><StatusBadge :status="r.status" /></td>
          <td class="source">{{ shortSource(r) }}</td>
        </tr>
      </tbody>
    </table>
  </div>
</template>

<style scoped>
.wrap {
  height: 100%;
}
table {
  width: 100%;
  min-width: 1180px;
  border-collapse: separate;
  border-spacing: 0;
  table-layout: fixed;
}
thead th {
  position: sticky;
  top: 0;
  z-index: 1;
  background: var(--bg-sunken);
  border-bottom: 1px solid var(--border-default);
  text-align: left;
  padding: 0;
  font: var(--text-caption-strong);
  color: var(--text-secondary);
}
.th-btn {
  display: flex;
  align-items: center;
  gap: var(--space-4);
  width: 100%;
  height: 32px;
  padding: 0 var(--space-8);
  border: 0;
  background: none;
  font: inherit;
  color: inherit;
  text-align: left;
}
.th-btn:hover:not(.static) {
  color: var(--text-primary);
}
th.num .th-btn {
  justify-content: flex-end;
}
.unit {
  font-weight: 400;
  color: var(--text-muted);
}
.flip {
  transform: rotate(180deg);
}
td {
  height: 32px;
  padding: 0 var(--space-8);
  border-bottom: 1px solid var(--border-subtle);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
td.num {
  text-align: right;
  font-weight: 500;
}
td.label {
  font-weight: 600;
}
td.source {
  color: var(--text-secondary);
}
tr.demo td.source {
  color: var(--text-muted);
  font-style: italic;
}
.litho {
  display: inline-flex;
  align-items: center;
  gap: var(--space-6);
}
tbody tr {
  cursor: pointer;
}
tbody tr:hover td,
tbody tr.hover td {
  background: var(--bg-hover);
}
tbody tr.selected td {
  background: var(--bg-selected);
}
tbody tr.selected td:first-child {
  box-shadow: inset 3px 0 0 var(--bg-accent);
}
tbody tr:focus-visible {
  outline: 2px solid var(--border-focus);
  outline-offset: -2px;
}
</style>
