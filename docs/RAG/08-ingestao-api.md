# 8. Pipeline e API de ingestão

Código: `backend/app/ingestion/pipeline.py`, `backend/app/ingestion/jobs.py`,
`backend/app/routers/ingestion.py`, `backend/app/schemas/ingestion.py`
Testes: `backend/tests/test_ingestion.py` (seção `app.ingestion.pipeline`),
`backend/tests/test_ingestion_api.py`

## Pipeline (`app.ingestion.pipeline`)

É o único lugar que encadeia as etapas [parsing](01-parsing.md),
[chunking](02-chunking.md) e [embedding](03-embedding.md). Não há script de
linha de comando para a ingestão; ela roda pela API.

### Pastas (`Paths`)

`Paths.of(root)` resolve as pastas a partir de `root`, ou de
[`data_dir()`](04-indice.md) quando `root` é omitido:

| Propriedade | Pasta | Conteúdo |
|---|---|---|
| `raw` | `<data>/raw_pdfs` | PDFs de entrada |
| `parsed` | `<data>/parsed` | `<doc>.jsonl` |
| `embeddings` | `<data>/embeddings` | `<doc>.npz` |

### Funções

| Função | Etapas | Lê | Grava |
|---|---|---|---|
| `chunk_documents(root, doc_ids, on_document)` | parse + chunking | PDFs | `.jsonl` |
| `embed_documents(encoder, root, doc_ids, force, on_document)` | embedding | `.jsonl` | `.npz` |
| `ingest(encoder, root, doc_ids, force, on_document)` | as três, documento por documento | PDFs | `.jsonl` e `.npz` |

- `doc_ids=None` processa todos os documentos encontrados, em ordem alfabética.
  Ids repetidos são processados uma vez só.
- **Documento ausente:** se faltar algum dos `doc_ids` pedidos, ou se não houver
  documento nenhum, a função levanta `DocumentNotFoundError` *antes* de processar
  qualquer coisa.
- `force=True` ignora o [cache por fingerprint](03-embedding.md#cache-por-fingerprint).
- `on_document` é chamado a cada documento concluído. Os jobs usam esse callback
  para mostrar o progresso.
- `write_chunks` e `read_chunks` gravam e leem o `.jsonl`
  (`{"text": ..., "metadata": ...}` por linha).

Cada função devolve um `DocumentReport` por documento:

| Campo | Conteúdo |
|---|---|
| `doc_id` | documento |
| `chunks` | número de chunks |
| `types` | contagem por tipo, por exemplo `{"text": 17}` |
| `pages` | páginas com texto; `null` no `/embedding`, que não lê o PDF |
| `embedding` | `embedded`, `cached` ou `skipped` (quando só houve chunking) |
| `seconds` | tempo gasto no documento |

## API: `/api/ingestion`

| Endpoint | Execução | Resposta |
|---|---|---|
| `POST /api/ingestion` | **background**: `ingest` | `202` + job |
| `POST /api/ingestion/chunking` | **síncrono**: `chunk_documents` | `200` + relatório |
| `POST /api/ingestion/embedding` | **background**: `embed_documents` | `202` + job |
| `GET /api/ingestion/jobs/{job_id}` | — | estado e progresso do job |

Corpo dos POSTs:

```json
{"doc_ids": ["PBPV7Q89BN"], "force_embed": false}
```

Os dois campos são opcionais. `doc_ids` omitido significa todos os documentos;
`doc_ids: []` dá 422. O `/chunking` aceita só `doc_ids`.

### Exemplo

```bash
# Fluxo completo de todos os PDFs de data/raw_pdfs
curl -s -X POST localhost:8000/api/ingestion -H 'content-type: application/json' -d '{}'
# -> 202 {"job_id": "da2f…", "kind": "ingestion", "status": "pending", ...}

curl -s localhost:8000/api/ingestion/jobs/da2f…
# -> {"status": "succeeded", "documents": [{"doc_id": "PBPV7Q89BN", "pages": 5,
#      "chunks": 17, "embedding": "cached", ...}, ...], ...}
```

### Job (`IngestionJob`)

| Campo | Conteúdo |
|---|---|
| `job_id` | id hexadecimal (uuid4) |
| `kind` | `ingestion` ou `embedding` |
| `status` | `pending` → `running` → `succeeded` ou `failed` |
| `doc_ids`, `force_embed` | o que foi pedido |
| `created_at`, `started_at`, `finished_at` | datas em UTC |
| `error` | `"<Tipo>: <mensagem>"` se o job falhou |
| `documents` | relatórios dos documentos **já concluídos**, que crescem durante o job |

### Erros

| Código | Quando |
|---|---|
| `404` | `doc_id` que não existe, nenhum PDF em `raw_pdfs`, nenhum `.jsonl` para o `/embedding`, ou `job_id` desconhecido |
| `409` | já existe uma ingestão em andamento (job ou chunking) |
| `422` | corpo inválido |

A existência dos documentos é verificada **na requisição**, antes do `202`. Erros
óbvios não viram jobs com falha.

## Execução em background (`app.ingestion.jobs`)

```mermaid
sequenceDiagram
    participant C as Cliente
    participant R as Router
    participant JM as JobManager
    participant T as Thread do threadpool
    C->>R: POST /api/ingestion
    R->>R: confere doc_ids (404)
    R->>JM: create() reserva a vez (409 se ocupado)
    R-->>C: 202 {job_id, status: pending}
    R->>T: BackgroundTasks.add_task(run)
    T->>T: running: ingest(...), anexa relatórios
    T->>T: ChunkManager.load() e troca app.state.chunks
    T->>JM: succeeded ou failed e libera a vez
    C->>R: GET /api/ingestion/jobs/{id}
    R-->>C: status + documentos
```

- **Mecanismo:** `BackgroundTasks` do FastAPI. A tarefa roda numa thread do
  threadpool *depois* que o `202` é enviado. É uma thread do próprio backend, não
  um processo separado, para reaproveitar o bge-m3 que já está carregado em
  `app.state.encoder` e não carregar uma segunda cópia (~2 GB). O torch libera o GIL
  durante o cálculo, então a API continua respondendo buscas durante o job.
- **Uma escrita por vez:** o `JobManager` tem um lock com um único dono, que é o
  `job_id` ativo ou `"chunking"`. Dois processos escrevendo ao mesmo tempo
  poderiam gravar um `.jsonl` enquanto o outro embeda a versão anterior dele.
  A vez é reservada **já na requisição**, antes do `202`, e liberada no `finally`
  do job, com sucesso ou falha.
- **Recarga da busca:** no sucesso, `ChunkManager.load(data_dir)` é atribuído a
  `app.state.chunks` de uma vez, e as buscas em andamento seguem com a
  referência antiga. No erro, o índice não muda.
- **Falha:** a exceção vai para `job.error` e para o log (`log.exception`).

### Por que o `/chunking` não recarrega a busca

Os chunks novos ainda não têm embeddings. Ao recarregar, o
[`ChunkManager.load`](04-indice.md) ignoraria os documentos com `chunk_ids`
diferentes, e eles sumiriam da busca. Sem recarregar, a busca continua com o
índice anterior, que é consistente. Rode `/embedding` depois de `/chunking`
para atualizar a busca.

## Limitações

- **Os jobs vivem na memória.** Um restart do backend perde o histórico e
  interrompe um job em andamento. Os arquivos que já foram gravados ficam.
- **Não há cancelamento de job** nem listagem de jobs, só consulta por id.
- **Os arquivos não são gravados de forma atômica.** Se o processo cair no
  meio da gravação de um `.jsonl` ou `.npz`, o arquivo fica corrompido ou pela
  metade.
- **Não há upload de PDF pela API.** Os PDFs são colocados em `data/raw_pdfs/`,
  que no Docker é o volume `./data`.
- **Um `/chunking` sem `/embedding`** deixa o disco inconsistente até o próximo
  embedding (ver [limitações do índice](04-indice.md#limitações)).
