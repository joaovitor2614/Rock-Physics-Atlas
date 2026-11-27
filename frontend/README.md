# Frontend do RockPhys Atlas

Vue 3 + Vite + TypeScript. Por enquanto roda com dados de demonstração (`src/api/mock.ts`), sem backend.

```sh
npm install
npm run dev        # http://localhost:5173
npm run build      # typecheck + build
```

## Tela

Uma página só: busca, filtros, crossplot (Vp × φ, Vs × Vp, ρ × φ), tabela e painel de origem de cada valor.

## Dados

- Registros com `demo: false` vêm de tabelas reais de `data/parsed`.
- Registros com `demo: true` são sintéticos, pertencem ao documento `demo` e nunca são atribuídos a um artigo.

`src/api/client.ts` é o único ponto a trocar por chamadas ao FastAPI (`/api`, já com proxy no `vite.config.ts`).
