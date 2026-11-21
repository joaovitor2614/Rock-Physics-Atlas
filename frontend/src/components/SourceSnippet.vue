<script setup lang="ts">
/**
 * Mostra o trecho de origem como ele está no chunk: linhas de tabela markdown
 * viram uma tabela, o resto é prosa em serifa. Os valores extraídos ficam
 * marcados, sem reescrever o texto.
 */
import { computed } from 'vue'

const props = withDefaults(defineProps<{ snippet: string; highlight: string[]; dense?: boolean }>(), { dense: false })

type Seg = { text: string; hit: boolean }
type Block = { kind: 'text'; segs: Seg[] } | { kind: 'table'; head: Seg[][]; rows: Seg[][][] }

function segment(text: string): Seg[] {
  const hl = props.highlight.filter(Boolean)
  if (!hl.length) return [{ text, hit: false }]
  const escaped = hl.map((h) => h.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).sort((a, b) => b.length - a.length)
  const re = new RegExp(`(${escaped.join('|')})`, 'g')
  return text
    .split(re)
    .filter((s) => s !== '')
    .map((s) => ({ text: s, hit: hl.includes(s) }))
}

const cells = (line: string) =>
  line
    .trim()
    .replace(/^\|/, '')
    .replace(/\|$/, '')
    .split('|')
    .map((c) => segment(c.trim()))

const blocks = computed<Block[]>(() => {
  const out: Block[] = []
  for (const line of props.snippet.split('\n')) {
    const isTable = /^\s*\|.*\|\s*$/.test(line)
    if (/^\s*\|[\s:\-|]+\|\s*$/.test(line)) continue
    const last = out[out.length - 1]
    if (isTable) {
      if (last?.kind === 'table') last.rows.push(cells(line))
      else out.push({ kind: 'table', head: cells(line), rows: [] })
    } else if (line.trim()) {
      out.push({ kind: 'text', segs: segment(line) })
    }
  }
  return out
})
</script>

<template>
  <figure class="snippet" :class="{ dense }">
    <template v-for="(b, i) in blocks" :key="i">
      <p v-if="b.kind === 'text'" class="prose">
        <template v-for="(s, j) in b.segs" :key="j">
          <mark v-if="s.hit">{{ s.text }}</mark>
          <template v-else>{{ s.text }}</template>
        </template>
      </p>
      <div v-else class="table-wrap scroll">
        <table>
          <thead>
            <tr>
              <th v-for="(c, j) in b.head" :key="j">
                <template v-for="(s, k) in c" :key="k">
                  <mark v-if="s.hit">{{ s.text }}</mark>
                  <template v-else>{{ s.text }}</template>
                </template>
              </th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(r, j) in b.rows" :key="j" :class="{ hit: r.some((c) => c.some((s) => s.hit)) }">
              <td v-for="(c, k) in r" :key="k">
                <template v-for="(s, m) in c" :key="m">
                  <mark v-if="s.hit">{{ s.text }}</mark>
                  <template v-else>{{ s.text }}</template>
                </template>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </template>
  </figure>
</template>

<style scoped>
.snippet {
  margin: 0;
  display: flex;
  flex-direction: column;
  gap: var(--space-8);
}
.prose {
  font: var(--text-quote);
  color: var(--text-primary);
}
.dense .prose {
  font-size: 14px;
  line-height: 22px;
}
.table-wrap {
  border: 1px solid var(--border-default);
  border-radius: var(--radius-sm);
  background: var(--bg-surface);
}
table {
  border-collapse: collapse;
  width: 100%;
  font: 400 13px/18px var(--font-source);
}
th,
td {
  padding: 5px var(--space-8);
  text-align: left;
  white-space: nowrap;
  border-bottom: 1px solid var(--border-subtle);
}
th {
  font-weight: 600;
  background: var(--bg-sunken);
}
tr:last-child td {
  border-bottom: 0;
}
tr.hit td {
  background: #fdf8e6;
}
</style>
