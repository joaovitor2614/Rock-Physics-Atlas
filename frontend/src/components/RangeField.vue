<script setup lang="ts">
/**
 * Intervalo numérico com histograma da distribuição atual por trás do trilho.
 * O histograma mostra onde estão os dados antes de o usuário cortar a faixa.
 */
import { computed } from 'vue'

const props = withDefaults(
  defineProps<{
    modelValue: [number, number]
    min: number
    max: number
    step?: number
    unit: string
    label: string
    values?: number[]
    bins?: number
  }>(),
  { step: 1, values: () => [], bins: 20 },
)
const emit = defineEmits<{ 'update:modelValue': [[number, number]] }>()

const histogram = computed(() => {
  const counts = new Array(props.bins).fill(0)
  const w = (props.max - props.min) / props.bins
  for (const v of props.values) {
    const i = Math.min(props.bins - 1, Math.max(0, Math.floor((v - props.min) / w)))
    counts[i]++
  }
  const peak = Math.max(1, ...counts)
  return counts.map((c, i) => {
    const lo = props.min + i * w
    return { h: c / peak, inRange: lo + w > props.modelValue[0] && lo < props.modelValue[1] }
  })
})

const pct = (v: number) => ((v - props.min) / (props.max - props.min)) * 100

function setLo(e: Event) {
  const v = Math.min(Number((e.target as HTMLInputElement).value), props.modelValue[1] - props.step)
  emit('update:modelValue', [v, props.modelValue[1]])
}
function setHi(e: Event) {
  const v = Math.max(Number((e.target as HTMLInputElement).value), props.modelValue[0] + props.step)
  emit('update:modelValue', [props.modelValue[0], v])
}
</script>

<template>
  <div class="range">
    <div class="hist" aria-hidden="true">
      <span v-for="(b, i) in histogram" :key="i" :class="{ in: b.inRange }" :style="{ height: `${Math.max(2, b.h * 28)}px` }" />
    </div>
    <div class="track">
      <div class="fill" :style="{ left: `${pct(modelValue[0])}%`, right: `${100 - pct(modelValue[1])}%` }" />
      <input
        type="range"
        :min="min"
        :max="max"
        :step="step"
        :value="modelValue[0]"
        :aria-label="`${label}, mínimo`"
        @input="setLo"
      />
      <input
        type="range"
        :min="min"
        :max="max"
        :step="step"
        :value="modelValue[1]"
        :aria-label="`${label}, máximo`"
        @input="setHi"
      />
    </div>
    <div class="inputs">
      <label>
        <span class="sr-only">{{ label }} mínimo</span>
        <input type="number" :min="min" :max="modelValue[1]" :step="step" :value="modelValue[0]" @change="setLo" />
        <span class="unit">{{ unit }}</span>
      </label>
      <span class="sep" aria-hidden="true">a</span>
      <label>
        <span class="sr-only">{{ label }} máximo</span>
        <input type="number" :min="modelValue[0]" :max="max" :step="step" :value="modelValue[1]" @change="setHi" />
        <span class="unit">{{ unit }}</span>
      </label>
    </div>
  </div>
</template>

<style scoped>
.range {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
}
.hist {
  display: flex;
  align-items: flex-end;
  gap: 1px;
  height: 28px;
  padding: 0 7px;
}
.hist span {
  flex: 1;
  background: var(--border-default);
  border-radius: 1px 1px 0 0;
}
.hist span.in {
  background: #9bb9c6;
}
.track {
  position: relative;
  height: 16px;
  margin: 0 0 var(--space-4);
}
.track::before,
.fill {
  content: '';
  position: absolute;
  top: 7px;
  height: 2px;
  border-radius: 1px;
}
.track::before {
  left: 7px;
  right: 7px;
  background: var(--border-default);
}
.fill {
  background: var(--bg-accent);
  margin: 0 7px;
}
.track input {
  position: absolute;
  inset: 0;
  width: 100%;
  margin: 0;
  background: none;
  pointer-events: none;
  appearance: none;
}
.track input::-webkit-slider-thumb {
  appearance: none;
  pointer-events: auto;
  width: 14px;
  height: 14px;
  border-radius: 50%;
  background: var(--bg-surface);
  border: 2px solid var(--bg-accent);
  cursor: grab;
}
.track input::-moz-range-thumb {
  pointer-events: auto;
  width: 10px;
  height: 10px;
  border-radius: 50%;
  background: var(--bg-surface);
  border: 2px solid var(--bg-accent);
  cursor: grab;
}
.inputs {
  display: flex;
  align-items: center;
  gap: var(--space-8);
}
.inputs label {
  flex: 1;
  display: flex;
  align-items: center;
  height: 28px;
  padding: 0 var(--space-8);
  border: 1px solid var(--border-default);
  border-radius: var(--radius-sm);
  background: var(--bg-surface);
}
.inputs label:focus-within {
  border-color: var(--border-focus);
  box-shadow: 0 0 0 2px var(--bg-accent-weak);
}
.inputs input {
  width: 100%;
  min-width: 0;
  border: 0;
  padding: 0;
  background: none;
  outline: none;
  font: var(--text-ui);
  -moz-appearance: textfield;
}
.inputs input::-webkit-inner-spin-button {
  appearance: none;
}
.unit {
  font: var(--text-caption);
  color: var(--text-muted);
}
.sep {
  color: var(--text-muted);
  font: var(--text-caption);
}
</style>
