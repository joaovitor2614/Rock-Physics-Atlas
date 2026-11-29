# 4. Índice em memória (`ChunkManager`)

Código: `backend/app/core/chunk.py`
Testes: `backend/tests/test_api.py` (`test_load_skips_docs_without_or_with_stale_embeddings`,
`test_data_dir_comes_from_env`), `backend/tests/test_ingestion.py`

## O que faz

Carrega para a memória tudo o que a [busca](05-busca.md) precisa: textos,
metadados, vetores densos e pesos esparsos de todos os documentos ingeridos.
Não há banco de dados nem índice vetorial. Com algumas centenas ou poucos
milhares de chunks, a busca é uma multiplicação matriz-vetor em numpy.

## Pasta de dados: `data_dir()`

Devolve `RPA_DATA_DIR`, se a variável estiver definida, ou `data/` na raiz do
repositório. No Docker, `RPA_DATA_DIR=/app/data`, que é o volume `./data`.

O backend resolve essa pasta uma vez, no boot, e a guarda em `app.state.data_dir`
(ver [09-operacao.md](09-operacao.md)).

## Estrutura

`ChunkManager` é um dataclass com arrays alinhados pelo índice global do chunk:

| Campo | Forma | Conteúdo |
|---|---|---|
| `texts` | `list[str]`, N | texto completo de cada chunk |
| `metadata` | `list[dict]`, N | metadados do chunking (`doc_id`, `page`, `type`, `section`, `caption`, `chunk_id`…) |
| `dense` | `(N, 1024)` float32 | vetores densos normalizados |
| `sparse_rows` | `(nnz,)` int64 | chunk dono de cada peso |
| `sparse_tokens` | `(nnz,)` int32 | token de cada peso |
| `sparse_weights` | `(nnz,)` float32 | valor do peso |

Os pesos esparsos de **todos** os chunks ficam em três arrays paralelos: o
i-ésimo peso é do token `sparse_tokens[i]` no chunk `sparse_rows[i]`. É o
formato COO, convertido do CSR do `.npz` com `np.repeat` sobre `np.diff(indptr)`.
Assim, a pontuação esparsa de uma pergunta é calculada de forma vetorizada,
sem laço por chunk.

Além dos campos, há `len(manager)` (número de chunks) e `manager.doc_ids`
(documentos carregados, em ordem).

## Carregamento: `ChunkManager.load(root=None)`

Para cada `<root>/parsed/*.jsonl`, em ordem alfabética:

1. Se não existir `<root>/embeddings/<doc>.npz`, o documento é **ignorado** com um
   aviso no log.
2. Se os `chunk_ids` do `.npz` forem diferentes dos `chunk_id` do `.jsonl`
   (outro chunking, outra ordem), o documento também é **ignorado** com aviso. Um
   vetor associado ao texto errado devolveria trechos sem relação com a pergunta.
3. Se não, os arrays do documento são concatenados aos anteriores.

Sem nenhum chunk válido, o `load` devolve um `ChunkManager` vazio e registra um aviso.
O backend sobe mesmo assim, e a busca devolve listas vazias.

## Quando é carregado

- No **boot** do backend, a não ser que `create_app(chunks=...)` receba um índice
  pronto, como fazem os testes.
- No **fim de cada job de ingestão ou embedding bem-sucedido**. O índice novo é
  carregado inteiro e substitui `app.state.chunks` numa única atribuição. Uma
  busca em andamento continua com a referência antiga (ver
  [08-ingestao-api.md](08-ingestao-api.md)).

## Limitações

- **A validação compara ids, não conteúdo.** Se um documento for re-chunkado
  (`POST /api/ingestion/chunking`) e os `chunk_id` continuarem iguais mas o
  texto mudar, por exemplo depois de um ajuste na limpeza do texto, o próximo
  `load` aceita os vetores antigos para o texto novo. Isso acontece no próximo
  boot ou no fim de um job de embedding de *outro* documento. O fingerprint do
  `.npz` detectaria o caso, mas não é conferido no `load`. Para não cair nisso,
  rode `/embedding` depois de todo `/chunking`.
- **Recarga completa.** Cada job relê todos os documentos, não só os alterados.
  Com o corpus atual, isso leva pouco tempo.
- **Tudo em memória.** Com dezenas de milhares de chunks, a memória e o laço de
  filtro em Python (ver [05-busca.md](05-busca.md)) passam a pesar. Nesse ponto
  valeria um índice vetorial (pgvector, FAISS).
