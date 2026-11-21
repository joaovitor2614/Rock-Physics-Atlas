<script setup lang="ts">
import { computed } from 'vue'
import { EVAL } from '@/api/mock'
import { fmt } from '@/api/vocab'
import AppIcon from '@/components/AppIcon.vue'
import ViewHeader from '@/components/ViewHeader.vue'

const e = EVAL
const pct = (v: number) => `${fmt(v * 100, 0)} %`

/* ---------- recall@k ---------- */
const W = 560
const H = 280
const M = { top: 16, right: 132, bottom: 40, left: 48 }
const iw = W - M.left - M.right
const ih = H - M.top - M.bottom
const xs = (k: number) => M.left + ((k - 1) / (20 - 1)) * iw
const ys = (v: number) => M.top + ih - ((v - 0.2) / (1 - 0.2)) * ih
const STYLE: Record<string, { stroke: string; dash: string; width: number }> = {
  hybrid: { stroke: 'var(--bg-accent)', dash: '', width: 2.4 },
  dense: { stroke: 'var(--plot-model)', dash: '', width: 1.4 },
  bm25: { stroke: 'var(--plot-model)', dash: '6 3', width: 1.4 },
  sparse: { stroke: 'var(--plot-model)', dash: '2 3', width: 1.4 },
}
const lines = computed(() => {
  const ls = e.retrieval.series.map((s) => ({
    ...s,
    ...STYLE[s.key],
    d: s.values.map((v, i) => `${i ? 'L' : 'M'}${xs(e.retrieval.ks[i]).toFixed(1)},${ys(v).toFixed(1)}`).join(''),
    ly: ys(s.values[s.values.length - 1]) + 4,
  }))
  const sorted = [...ls].sort((a, b) => a.ly - b.ly)
  for (let i = 1; i < sorted.length; i++) if (sorted[i].ly - sorted[i - 1].ly < 14) sorted[i].ly = sorted[i - 1].ly + 14
  return ls
})
const at5 = e.retrieval.series.map((s) => ({ label: s.label, v: s.values[e.retrieval.ks.indexOf(5)] }))

/* ---------- medido × citado ---------- */
const o = e.origin
const total = o.tp + o.fn + o.fp + o.tn
const acc = (o.tp + o.tn) / total
</script>

<template>
  <ViewHeader title="Avaliação" subtitle="Qualidade da recuperação e da extração contra o gold set" />

  <div class="body scroll">
    <div class="gold">
      <AppIcon name="info" :size="18" />
      <div>
        <strong>O gold set ainda não existe.</strong>
        <p>
          O plano é anotar à mão {{ e.goldTarget[0] }} a {{ e.goldTarget[1] }} valores do corpus. Até lá, os números desta página
          são ilustrativos e servem só para validar o layout dos relatórios.
        </p>
      </div>
      <div class="gold-progress">
        <span class="g-num">{{ e.goldValues }}</span>
        <span class="muted">de {{ e.goldTarget[0] }} valores anotados</span>
      </div>
    </div>

    <div class="grid">
      <section class="card">
        <header>
          <h2>Extração por propriedade</h2>
          <p class="muted">Precisão e recall de cada valor extraído contra a anotação manual</p>
        </header>
        <table class="pr">
          <thead>
            <tr>
              <th>Propriedade</th>
              <th>Precisão</th>
              <th>Recall</th>
              <th class="num">Valores no gold</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="r in e.extraction" :key="r.prop">
              <td class="prop">{{ r.prop }}</td>
              <td>
                <span class="meter"><span :style="{ width: pct(r.precision).replace(' ', '') }" /></span>
                <span class="mv">{{ pct(r.precision) }}</span>
              </td>
              <td>
                <span class="meter rec"><span :style="{ width: pct(r.recall).replace(' ', '') }" /></span>
                <span class="mv">{{ pct(r.recall) }}</span>
              </td>
              <td class="num muted">{{ r.n }}</td>
            </tr>
          </tbody>
        </table>
        <p class="foot">
          O recall de φ é o mais baixo: muitas porosidades aparecem em fração (0,26) em colunas sem unidade, como na Tabela 9 de
          Paiva (2021).
        </p>
      </section>

      <section class="card">
        <header>
          <h2>Medido ou citado</h2>
          <p class="muted">Classificação da origem de {{ total }} valores</p>
        </header>
        <div class="cm">
          <span />
          <span class="cm-h">Previsto medido</span>
          <span class="cm-h">Previsto citado</span>
          <span class="cm-r">Anotado medido</span>
          <span class="cell good">{{ o.tp }}</span>
          <span class="cell bad">{{ o.fn }}</span>
          <span class="cm-r">Anotado citado</span>
          <span class="cell bad">{{ o.fp }}</span>
          <span class="cell good">{{ o.tn }}</span>
        </div>
        <p class="foot">
          Acurácia de {{ pct(acc) }}. O erro mais caro é tratar um valor citado como medido ({{ o.fp }} casos): ele duplica
          dados de outro artigo no crossplot.
        </p>
      </section>

      <section class="card wide">
        <header>
          <h2>Recuperação: recall@k</h2>
          <p class="muted">Fração das perguntas do gold em que o chunk certo aparece entre os k primeiros resultados</p>
        </header>
        <div class="chart-row">
          <svg :viewBox="`0 0 ${W} ${H}`" :width="W" :height="H" role="img" aria-label="Recall em função de k para quatro métodos de busca">
            <g class="grid-l">
              <line v-for="v in [0.2, 0.4, 0.6, 0.8, 1]" :key="v" :x1="M.left" :x2="M.left + iw" :y1="ys(v)" :y2="ys(v)" />
            </g>
            <g class="ax">
              <text v-for="v in [0.2, 0.4, 0.6, 0.8, 1]" :key="`y${v}`" :x="M.left - 8" :y="ys(v) + 4" text-anchor="end">
                {{ fmt(v * 100, 0) }} %
              </text>
              <text v-for="k in e.retrieval.ks" :key="`x${k}`" :x="xs(k)" :y="M.top + ih + 16" text-anchor="middle">{{ k }}</text>
              <text class="t" :x="M.left + iw / 2" :y="H - 4" text-anchor="middle">k (resultados considerados)</text>
              <line :x1="xs(5)" :x2="xs(5)" :y1="M.top" :y2="M.top + ih" class="k5" />
            </g>
            <path
              v-for="l in lines"
              :key="l.key"
              :d="l.d"
              fill="none"
              :stroke="l.stroke"
              :stroke-width="l.width"
              :stroke-dasharray="l.dash"
            />
            <g class="lbl">
              <text
                v-for="l in lines"
                :key="`l${l.key}`"
                :x="M.left + iw + 8"
                :y="l.ly"
                :class="{ strong: l.key === 'hybrid' }"
              >
                {{ l.label }}
              </text>
            </g>
          </svg>
          <div class="at5">
            <h3>Em k = 5</h3>
            <dl>
              <template v-for="a in at5" :key="a.label">
                <dt>{{ a.label }}</dt>
                <dd>{{ pct(a.v) }}</dd>
              </template>
            </dl>
            <p class="muted">
              k = 5 é quantos chunks o extrator recebe por pergunta. A fusão do denso com o BM25 por RRF é a candidata
              padrão; o esparso do bge-m3 sozinho fica atrás do BM25 em termos raros como “Gassmann”.
            </p>
          </div>
        </div>
      </section>
    </div>
  </div>
</template>

<style scoped>
.body {
  flex: 1;
  min-height: 0;
  padding: var(--space-16) var(--space-20) var(--space-24);
  display: flex;
  flex-direction: column;
  gap: var(--space-16);
}
.gold {
  display: flex;
  align-items: center;
  gap: var(--space-12);
  padding: var(--space-12) var(--space-16);
  border: 1px dashed var(--border-strong);
  border-radius: var(--radius-md);
  background: var(--bg-surface);
  color: var(--text-secondary);
}
.gold strong {
  color: var(--text-primary);
}
.gold p {
  color: var(--text-secondary);
  max-width: 720px;
}
.gold-progress {
  margin-left: auto;
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  font: var(--text-caption);
}
.g-num {
  font: var(--text-data-large);
  color: var(--text-primary);
}
.grid {
  display: grid;
  grid-template-columns: minmax(0, 1.3fr) minmax(0, 1fr);
  gap: var(--space-16);
}
.card {
  background: var(--bg-surface);
  border: 1px solid var(--border-default);
  border-radius: var(--radius-md);
  padding: var(--space-16);
  min-width: 0;
}
.card.wide {
  grid-column: 1 / -1;
}
.card header {
  margin-bottom: var(--space-16);
}
.card h2 {
  font: var(--text-heading);
}
.card header p {
  font: var(--text-caption);
  margin-top: var(--space-2);
}
.pr {
  width: 100%;
  border-collapse: collapse;
}
.pr th {
  text-align: left;
  font: var(--text-caption-strong);
  color: var(--text-secondary);
  padding: 0 var(--space-8) var(--space-6) 0;
  border-bottom: 1px solid var(--border-default);
}
.pr td {
  padding: var(--space-8) var(--space-8) var(--space-8) 0;
  border-bottom: 1px solid var(--border-subtle);
}
.pr .num {
  text-align: right;
}
.prop {
  font: var(--text-ui-strong);
  width: 90px;
}
.meter {
  display: inline-block;
  vertical-align: middle;
  width: 120px;
  height: 6px;
  border-radius: 3px;
  background: var(--bg-sunken);
  box-shadow: inset 0 0 0 1px var(--border-subtle);
  overflow: hidden;
}
.meter span {
  display: block;
  height: 100%;
  background: var(--bg-accent);
}
.meter.rec span {
  background: #6f97a8;
}
.mv {
  display: inline-block;
  width: 44px;
  margin-left: var(--space-8);
  text-align: right;
  font-weight: 600;
}
.foot {
  margin-top: var(--space-12);
  font: var(--text-caption);
  color: var(--text-secondary);
}
.cm {
  display: grid;
  grid-template-columns: 120px 1fr 1fr;
  gap: var(--space-4);
  align-items: center;
}
.cm-h {
  font: var(--text-caption-strong);
  color: var(--text-secondary);
  text-align: center;
  padding-bottom: var(--space-4);
}
.cm-r {
  font: var(--text-caption-strong);
  color: var(--text-secondary);
}
.cell {
  height: 56px;
  display: grid;
  place-items: center;
  border-radius: var(--radius-sm);
  font: var(--text-data-large);
}
.cell.good {
  background: var(--status-ok-weak);
  color: var(--status-ok);
}
.cell.bad {
  background: var(--status-error-weak);
  color: var(--status-error);
}
.chart-row {
  display: flex;
  gap: var(--space-24);
  align-items: flex-start;
  flex-wrap: wrap;
}
svg {
  max-width: 100%;
  height: auto;
  font-family: var(--font-ui);
}
.grid-l line {
  stroke: var(--plot-grid);
}
.ax text {
  font-size: 11px;
  fill: var(--text-muted);
}
.ax .t {
  font-size: 12px;
  font-weight: 600;
  fill: var(--text-secondary);
}
.k5 {
  stroke: var(--border-strong);
  stroke-dasharray: 2 3;
}
.lbl text {
  font-size: 12px;
  fill: var(--text-secondary);
}
.lbl text.strong {
  fill: var(--text-accent);
  font-weight: 600;
}
.at5 {
  flex: 1;
  min-width: 260px;
  max-width: 420px;
}
.at5 h3 {
  font: var(--text-caption-strong);
  color: var(--text-secondary);
  margin-bottom: var(--space-8);
}
.at5 dl {
  display: grid;
  grid-template-columns: 1fr auto;
  gap: var(--space-6) var(--space-16);
  margin: 0 0 var(--space-12);
}
.at5 dd {
  margin: 0;
  font-weight: 600;
  text-align: right;
}
.at5 p {
  font: var(--text-caption);
}
</style>
