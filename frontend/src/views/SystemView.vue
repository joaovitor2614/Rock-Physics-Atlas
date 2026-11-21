<script setup lang="ts">
import { ref } from 'vue'
import type { Lithology, ValidationStatus } from '@/api/types'
import { LITHOLOGIES } from '@/api/vocab'
import { useToast } from '@/composables/useToast'
import BaseButton from '@/components/BaseButton.vue'
import BaseDialog from '@/components/BaseDialog.vue'
import CheckRow from '@/components/CheckRow.vue'
import EmptyState from '@/components/EmptyState.vue'
import LithoSwatch from '@/components/LithoSwatch.vue'
import OriginMark from '@/components/OriginMark.vue'
import RangeField from '@/components/RangeField.vue'
import SegmentedControl from '@/components/SegmentedControl.vue'
import SourceSnippet from '@/components/SourceSnippet.vue'
import StatusBadge from '@/components/StatusBadge.vue'
import ViewHeader from '@/components/ViewHeader.vue'

const { push } = useToast()

const COLOR_GROUPS: { title: string; note: string; tokens: string[] }[] = [
  {
    title: 'Superfícies e tinta',
    note: 'Fundo mineral frio; texto grafite azulado.',
    tokens: ['bg-app', 'bg-surface', 'bg-sunken', 'bg-inverse', 'text-primary', 'text-secondary', 'text-muted', 'border-default'],
  },
  {
    title: 'Interação',
    note: 'Um único azul-petróleo para foco, seleção e ação principal.',
    tokens: ['bg-accent', 'bg-accent-hover', 'bg-accent-weak', 'bg-selected'],
  },
  {
    title: 'Validação',
    note: 'Sempre acompanhadas de ícone e texto.',
    tokens: ['status-ok', 'status-ok-weak', 'status-warn', 'status-warn-weak', 'status-error', 'status-error-weak'],
  },
  {
    title: 'Litologias',
    note: 'Cores de dados. Não aparecem em controles.',
    tokens: ['litho-sandstone', 'litho-shaly-sand', 'litho-unconsolidated', 'litho-siltstone', 'litho-shale', 'litho-carbonate'],
  },
]

const TYPE = [
  { name: 'Display', token: '--text-display', sample: 'Vp do arenito RO330B', spec: '28/34, 600' },
  { name: 'Title', token: '--text-title', sample: '9 RO 20 RJS, RO330B', spec: '20/26, 600' },
  { name: 'Heading', token: '--text-heading', sample: 'Filtros', spec: '15/20, 600' },
  { name: 'Body', token: '--text-body', sample: 'Determinado pelos autores neste trabalho.', spec: '14/20, 400' },
  { name: 'UI', token: '--text-ui', sample: 'Pressão efetiva 25 MPa', spec: '13/18, 400' },
  { name: 'Caption', token: '--text-caption', sample: '131 registros de 131', spec: '12/16, 400' },
  { name: 'Data large', token: '--text-data-large', sample: '2,654 km/s', spec: '22/26, 600' },
  { name: 'Source quote', token: '--text-quote', sample: 'Tabela 9: Valores médios das propriedades petrofísicas distribuídos por intervalos.', spec: 'Source Serif 4, 15/24' },
  { name: 'Identificador', token: '--text-id', sample: '371-DISSERT-Mario-Florencio-2021:t14', spec: 'Atkinson Mono, 12/16' },
]

const seg = ref<'vp-phi' | 'vs-vp' | 'rho-phi'>('vp-phi')
const range = ref<[number, number]>([15, 35])
const checked = ref(true)
const dialog = ref(false)
const STATUSES: ValidationStatus[] = ['ok', 'warn', 'pending', 'error']
const lithos = LITHOLOGIES.map((l) => l.key) as Lithology[]
</script>

<template>
  <ViewHeader title="Sistema de design" subtitle="Tokens e componentes usados nas telas" />

  <div class="body scroll">
    <section class="intro">
      <h2>Princípios</h2>
      <ul>
        <li><strong>A origem é parte do dado.</strong> Todo valor leva documento, página e trecho; medido e citado têm formas diferentes, não só cores diferentes.</li>
        <li><strong>A cor é das rochas.</strong> As litologias usam as cores e padrões dos perfis litológicos. A interface fica em tons neutros e um único azul-petróleo.</li>
        <li><strong>Densidade com respiro.</strong> Linhas de 32 px, números tabulares e unidades sempre visíveis no cabeçalho, nunca repetidas em cada célula.</li>
        <li><strong>O texto da fonte não é reescrito.</strong> Trechos aparecem em serifa, como no artigo, com os valores marcados.</li>
      </ul>
    </section>

    <section class="block">
      <h2>Cor</h2>
      <div class="colors">
        <div v-for="g in COLOR_GROUPS" :key="g.title" class="c-group">
          <h3>{{ g.title }}</h3>
          <p class="muted">{{ g.note }}</p>
          <ul>
            <li v-for="t in g.tokens" :key="t">
              <span class="chip" :style="{ background: `var(--${t})` }" />
              <code class="id">--{{ t }}</code>
            </li>
          </ul>
        </div>
      </div>
    </section>

    <section class="block">
      <h2>Tipografia</h2>
      <p class="muted lead">
        Atkinson Hyperlegible Next na interface: algarismos distintos (0 cortado, 1 com base) para leitura de tabelas.
        Source Serif 4 só para texto vindo dos artigos.
      </p>
      <table class="type">
        <tbody>
          <tr v-for="t in TYPE" :key="t.name">
            <td class="t-name">{{ t.name }}<span class="muted">{{ t.spec }}</span></td>
            <td :style="{ font: `var(${t.token})` }">{{ t.sample }}</td>
          </tr>
        </tbody>
      </table>
    </section>

    <section class="block">
      <h2>Litologia e origem</h2>
      <div class="row wrap">
        <span v-for="l in LITHOLOGIES" :key="l.key" class="litho">
          <LithoSwatch :lithology="l.key" :size="32" />
          {{ l.label }}
        </span>
      </div>
      <div class="row">
        <svg width="220" height="44" aria-label="Marcadores do crossplot">
          <template v-for="(l, i) in lithos.slice(0, 5)" :key="l">
            <circle :cx="16 + i * 20" cy="14" r="4" :fill="`var(--litho-${l})`" />
            <circle :cx="16 + i * 20" cy="32" r="3.4" fill="#fff" :stroke="`var(--litho-${l})`" stroke-width="1.6" />
          </template>
          <text x="120" y="18" class="svg-l">Medido</text>
          <text x="120" y="36" class="svg-l">Citado</text>
        </svg>
        <OriginMark origin="measured" />
        <OriginMark origin="cited" />
      </div>
    </section>

    <section class="block">
      <h2>Controles</h2>
      <div class="grid2">
        <div class="spec">
          <h3>Botões</h3>
          <div class="row">
            <BaseButton variant="primary" icon="download">Exportar CSV</BaseButton>
            <BaseButton icon="copy">Copiar citação</BaseButton>
            <BaseButton variant="ghost">Cancelar</BaseButton>
            <BaseButton variant="danger" icon="x" kbd="R">Rejeitar</BaseButton>
          </div>
          <div class="row">
            <BaseButton variant="primary" size="sm">Buscar</BaseButton>
            <BaseButton size="sm" icon="reset">Limpar filtros</BaseButton>
            <BaseButton variant="ghost" size="sm" icon="x" label="Fechar" />
            <BaseButton variant="primary" disabled>Desativado</BaseButton>
          </div>
        </div>
        <div class="spec">
          <h3>Seleção</h3>
          <SegmentedControl
            v-model="seg"
            :options="[
              { value: 'vp-phi', label: 'Vp × φ' },
              { value: 'vs-vp', label: 'Vs × Vp' },
              { value: 'rho-phi', label: 'ρ × φ' },
            ]"
            label="Eixos"
          />
          <div class="checks">
            <CheckRow label="Arenito limpo" :checked="checked" :count="47" @toggle="checked = !checked">
              <template #marker><LithoSwatch lithology="sandstone" /></template>
            </CheckRow>
            <CheckRow label="Carbonato" :checked="false" disabled note="fora do MVP">
              <template #marker><LithoSwatch lithology="carbonate" /></template>
            </CheckRow>
          </div>
        </div>
        <div class="spec">
          <h3>Intervalo com distribuição</h3>
          <RangeField
            v-model="range"
            :min="0"
            :max="40"
            unit="%"
            label="Porosidade"
            :values="[12, 14, 15, 17, 18, 18, 19, 20, 21, 22, 22, 23, 24, 24, 25, 25, 26, 27, 28, 30, 31, 33, 35]"
          />
        </div>
        <div class="spec">
          <h3>Validação</h3>
          <div class="row">
            <StatusBadge v-for="s in STATUSES" :key="s" :status="s" />
          </div>
          <div class="row">
            <StatusBadge v-for="s in STATUSES" :key="`c${s}`" :status="s" compact />
          </div>
        </div>
      </div>
    </section>

    <section class="block">
      <h2>Trecho de origem</h2>
      <div class="snip">
        <SourceSnippet
          :snippet="'Tabela 8: Parâmetros elásticos dos fluidos.\n| Fluido | Rho (g/cm3) | Vp (m/s) | K fl (GPa) |\n| Água | 1,058 | 1,64 | 2,85 |\n| Óleo | 0,828 | 1,278 | 1,353 |'"
          :highlight="['1,64']"
        />
      </div>
    </section>

    <section class="block">
      <h2>Estados</h2>
      <div class="states">
        <div class="state-card">
          <EmptyState icon="explore" title="Nenhum registro com esses filtros">
            Amplie a faixa de porosidade ou inclua registros sem pressão efetiva informada.
            <template #actions><BaseButton icon="reset">Limpar filtros</BaseButton></template>
          </EmptyState>
        </div>
        <div class="state-card">
          <EmptyState icon="alert" tone="error" title="Documento não encontrado no corpus">
            O PDF pode ter sido renomeado ou removido desde a última ingestão.
            <template #actions><BaseButton>Ver documentos do corpus</BaseButton></template>
          </EmptyState>
        </div>
        <div class="state-card loading-demo">
          <div class="skeleton" v-for="i in 5" :key="i" :style="{ width: `${90 - i * 9}%` }" />
          <p class="muted">Buscando registros relacionados à pergunta</p>
        </div>
      </div>
      <div class="row">
        <BaseButton @click="dialog = true">Abrir diálogo</BaseButton>
        <BaseButton @click="push('Registro enviado para a fila de revisão', 'ok')">Mostrar aviso de sucesso</BaseButton>
        <BaseButton @click="push('Não foi possível copiar: o navegador bloqueou a área de transferência', 'error')">
          Mostrar aviso de erro
        </BaseButton>
      </div>
    </section>
  </div>

  <BaseDialog :open="dialog" title="Excluir anotação do gold set?" description="O valor volta para a fila de revisão. Isso não altera o PDF nem os chunks." @close="dialog = false">
    <p class="muted">Vp = 2,654 km/s, 9 RO 20 RJS, RO330B (Paiva, 2021, p. 159).</p>
    <template #footer>
      <BaseButton variant="ghost" @click="dialog = false">Cancelar</BaseButton>
      <BaseButton variant="danger" @click="dialog = false">Excluir anotação</BaseButton>
    </template>
  </BaseDialog>
</template>

<style scoped>
.body {
  flex: 1;
  min-height: 0;
  padding: var(--space-20) var(--space-24) var(--space-32);
  display: flex;
  flex-direction: column;
  gap: var(--space-24);
}
.block,
.intro {
  background: var(--bg-surface);
  border: 1px solid var(--border-default);
  border-radius: var(--radius-md);
  padding: var(--space-20);
}
h2 {
  font: var(--text-title);
  margin-bottom: var(--space-12);
}
h3 {
  font: var(--text-ui-strong);
}
.intro ul {
  margin: 0;
  padding-left: var(--space-20);
  display: flex;
  flex-direction: column;
  gap: var(--space-6);
  font: var(--text-body);
  max-width: 880px;
}
.lead {
  margin-bottom: var(--space-12);
  max-width: 720px;
}
.colors {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: var(--space-20);
}
.c-group p {
  font: var(--text-caption);
  margin: var(--space-2) 0 var(--space-8);
}
.c-group ul {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: var(--space-6);
}
.c-group li {
  display: flex;
  align-items: center;
  gap: var(--space-8);
}
.chip {
  width: 28px;
  height: 20px;
  border-radius: var(--radius-xs);
  box-shadow: inset 0 0 0 1px rgb(23 36 43 / 0.12);
}
.type {
  width: 100%;
  border-collapse: collapse;
}
.type td {
  padding: var(--space-8) 0;
  border-bottom: 1px solid var(--border-subtle);
  vertical-align: baseline;
}
.t-name {
  width: 200px;
  font: var(--text-ui-strong);
}
.t-name span {
  display: block;
  font: var(--text-caption);
}
.row {
  display: flex;
  align-items: center;
  gap: var(--space-12);
  margin-top: var(--space-12);
}
.wrap {
  flex-wrap: wrap;
  gap: var(--space-20);
}
.litho {
  display: flex;
  align-items: center;
  gap: var(--space-8);
}
.svg-l {
  font: var(--text-caption);
  fill: var(--text-secondary);
}
.grid2 {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: var(--space-24);
}
.spec {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: var(--space-8);
}
.spec > :deep(.range) {
  align-self: stretch;
}
.spec .row {
  margin-top: 0;
}
.checks {
  max-width: 280px;
}
.snip {
  max-width: 560px;
}
.states {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: var(--space-16);
}
.state-card {
  border: 1px solid var(--border-subtle);
  border-radius: var(--radius-md);
  background: var(--bg-sunken);
}
.loading-demo {
  padding: var(--space-24);
  display: flex;
  flex-direction: column;
  gap: var(--space-8);
}
.skeleton {
  height: 12px;
  border-radius: var(--radius-xs);
  background: linear-gradient(90deg, var(--border-subtle), #f6f8f7, var(--border-subtle));
  background-size: 200% 100%;
  animation: shimmer 1.4s linear infinite;
}
@keyframes shimmer {
  from {
    background-position: 100% 0;
  }
  to {
    background-position: -100% 0;
  }
}
</style>
