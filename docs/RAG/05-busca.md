# 5. Busca (recuperação)

Código: `backend/app/retrieval/search.py` (função `search`),
`backend/app/routers/search.py` (`POST /api/search`), `backend/app/schemas/search.py`
Testes: `backend/tests/test_api.py`

## O que faz

Dada uma pergunta, devolve os `k` chunks mais relevantes do
[índice em memória](04-indice.md), com os scores parciais que explicam por que
cada chunk apareceu.

## Modos

| `mode` | Score | Indicado para |
|---|---|---|
| `dense` | cosseno entre o vetor da pergunta e o do chunk | sentido parecido, outras palavras ou outro idioma |
| `sparse` | soma de `peso_pergunta × peso_chunk` nos tokens em comum | termos exatos: "Gassmann", "Hertz-Mindlin", nomes de amostras |
| `hybrid` (padrão) | Reciprocal Rank Fusion das duas listas | uso geral |

### Pontuação densa

`chunks.dense @ vetor_da_pergunta`. Como os dois lados são normalizados, o
produto escalar é o cosseno.

### Pontuação esparsa (`_sparse_scores`)

1. A pergunta é embedada pelo mesmo `Embedder` e gera tokens e pesos.
2. `np.isin` marca, entre todos os pesos do índice, os de tokens que estão na pergunta.
3. Cada peso marcado é multiplicado pelo peso do mesmo token na pergunta.
4. `np.add.at` soma as contribuições no chunk dono (`sparse_rows`).

É o *lexical matching* do bge-m3, todo vetorizado e sem índice invertido.

### Fusão híbrida (RRF)

Os dois scores têm escalas diferentes: o cosseno fica por volta de 0,3 a 0,8 e
o esparso por volta de 0 a 0,3. O RRF usa só a **posição** de cada chunk em
cada ranking, então dispensa calibrar pesos:

```
score(c) = 1 / (RRF_K + posição_densa(c)) + 1 / (RRF_K + posição_esparsa(c))
RRF_K = 60
```

- Todo candidato tem posição densa.
- Só entram no ranking esparso os chunks com score esparso **maior que 0**, ou
  seja, com pelo menos um token em comum com a pergunta. Os outros recebem só a
  parcela densa.
- No modo `sparse`, chunks sem token em comum ficam fora do resultado, então
  ele pode devolver menos que `k` itens.
- Os empates são resolvidos pela ordem do índice (`argsort` estável).

O score híbrido fica sempre perto de 0,03 (no máximo 2/61 ≈ 0,033) e só serve
para comparar chunks entre si.

### Filtros

São aplicados *antes* do ranking, então as posições são calculadas só entre os
candidatos que passaram:

- `doc_ids`: restringe a esses documentos;
- `types`: `["text"]`, `["table"]` ou os dois.

Se os filtros excluírem tudo, ou o índice estiver vazio, o resultado é uma lista vazia.

## API: `POST /api/search`

Requisição (`SearchRequest`):

| Campo | Tipo | Padrão | Regra |
|---|---|---|---|
| `query` | string | obrigatório | não pode ser vazia nem só espaços (422) |
| `k` | int | 8 | de 1 a 50 |
| `mode` | `hybrid` \| `dense` \| `sparse` | `hybrid` | outro valor dá 422 |
| `doc_ids` | lista de strings | todos | — |
| `types` | lista de `text` \| `table` | todos | — |

```bash
curl -s -X POST localhost:8000/api/search -H 'content-type: application/json' \
  -d '{"query": "Vp arenito", "mode": "sparse", "types": ["table"], "k": 5}'
```

Resposta (`SearchResponse`): `query`, `mode`, `total_chunks` (tamanho do índice)
e `hits`. Cada hit (`ChunkHit`) traz:

| Campo | Conteúdo |
|---|---|
| `rank` | posição no resultado, a partir de 1 |
| `chunk_id`, `doc_id`, `source_file`, `page`, `type`, `section`, `caption` | proveniência |
| `text` | texto completo do chunk |
| `score` | score do modo pedido (RRF no `hybrid`) |
| `dense_score`, `sparse_score` | os dois scores, **em qualquer modo** |
| `dense_rank`, `sparse_rank` | posição em cada ranking (`null` se o chunk não entrou nele) |

O encode da pergunta pelo bge-m3 é síncrono e pesado. O router o executa com
`run_in_threadpool`, fora do event loop.

## Limitações

- **Sem rerank.** O README previa um rerank dos candidatos (cross-encoder).
  Ele não existe.
- **Filtro em Python.** `doc_ids` e `types` montam uma máscara com um laço sobre
  os metadados a cada busca. Isso é O(N), sem problema no tamanho atual.
- **Sem filtros de domínio** (litologia, método, ano), também previstos no
  README: os chunks não têm esses metadados.
- **Peso do corpus.** Uma dissertação tem 80% dos chunks, então tende a dominar
  os resultados de perguntas genéricas.
- **Sem medida de qualidade.** Não há gold set para medir recall@k.
