# Frontend do RockPhys Atlas

Vue 3 + Vite + TypeScript. Por enquanto roda com dados de demonstração (`src/api/mock.ts`), sem backend.

```sh
npm install
npm run dev        # http://localhost:5173
npm run build      # typecheck + build
```

## Telas

| Rota | Tela |
|---|---|
| `/` | Explorar: busca, filtros, crossplot (Vp × φ, Vs × Vp, ρ × φ), tabela e painel de origem |
| `/fonte/:docId` | Fonte: tabelas detectadas, trecho do chunk com as células marcadas, valores extraídos |
| `/revisao` | Fila de revisão dos valores sinalizados pela validação (atalhos A, C, R, J, K) |
| `/corpus` | Documentos e estado de cada etapa do pipeline |
| `/avaliacao` | Recall@k da busca, precisão e recall da extração, matriz medido × citado |
| `/sistema` | Tokens e componentes |

## Dados

- Registros com `demo: false` e os quatro primeiros itens da revisão vêm de tabelas reais de `data/parsed`.
- Registros com `demo: true` são sintéticos, pertencem ao documento `demo` e nunca são atribuídos a um artigo.
- As métricas de avaliação são ilustrativas até o gold set existir.

`src/api/client.ts` é o único ponto a trocar por chamadas ao FastAPI (`/api`, já com proxy no `vite.config.ts`).
