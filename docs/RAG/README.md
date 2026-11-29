# RAG do RockPhys Atlas: visão geral da implementação

Esta pasta documenta o sistema de RAG (Retrieval-Augmented Generation) **como ele
está implementado hoje** no código. O que está só planejado aparece marcado
como tal, na seção [Em andamento e próximos passos](#em-andamento-e-próximos-passos).

- Motivação, escopo do MVP e roadmap: [README da raiz](../../README.md).
- Próxima feature planejada (resposta gerada, `POST /api/query`): [PRD rag-query](../prd/prd-rag-query.md).

## Documentos por etapa

| # | Etapa | Documento | Código |
|---|---|---|---|
| 1 | Parsing dos PDFs | [01-parsing.md](01-parsing.md) | `backend/app/ingestion/parse.py` |
| 2 | Chunking | [02-chunking.md](02-chunking.md) | `backend/app/ingestion/chunk.py` |
| 3 | Embedding | [03-embedding.md](03-embedding.md) | `backend/app/ingestion/embed.py` |
| 4 | Índice em memória | [04-indice.md](04-indice.md) | `backend/app/core/chunk.py` |
| 5 | Busca (recuperação) | [05-busca.md](05-busca.md) | `backend/app/retrieval/search.py`, `backend/app/routers/search.py` |
| 6 | Componente generativo (LLM) | [06-llm.md](06-llm.md) | `backend/app/extraction/llm.py` |
| 7 | Extração estruturada | [07-extracao.md](07-extracao.md) | `backend/app/extraction/`, `scripts/extract.py` |
| 8 | Pipeline e API de ingestão | [08-ingestao-api.md](08-ingestao-api.md) | `backend/app/ingestion/pipeline.py`, `jobs.py`, `backend/app/routers/ingestion.py` |
| 9 | Operação: boot, Docker, configuração e testes | [09-operacao.md](09-operacao.md) | `backend/run.py`, `backend/app/main.py`, `docker-compose.yml` |

## O que o sistema faz

O objetivo do projeto não é responder perguntas em texto livre, mas transformar
artigos de física de rochas em **registros estruturados e rastreáveis** (Vp, Vs,
densidade, porosidade), cada um ligado ao trecho de onde saiu. O RAG é dividido
em duas metades:

1. **Ingestão (offline):** PDF → páginas → chunks com metadados → embeddings
   densos e esparsos gravados em disco.
2. **Consulta (online):** a pergunta é embedada com o mesmo modelo, a busca
   híbrida ranqueia os chunks, e o resultado vai para quem consome:
   - a API (`POST /api/search`), que devolve os chunks com proveniência;
   - a extração com LLM (`scripts/extract.py`), que transforma chunks de tabela
     em registros validados.

## Fluxo ponta a ponta

```mermaid
flowchart LR
    subgraph ING["Ingestão (POST /api/ingestion)"]
        PDF["data/raw_pdfs/*.pdf"] --> P["parse_pdf<br/>PyMuPDF"]
        P --> C["chunk_pages<br/>seções + tabelas"]
        C --> J["data/parsed/*.jsonl"]
        J --> E["Embedder<br/>bge-m3"]
        E --> N["data/embeddings/*.npz"]
    end

    subgraph QRY["Consulta"]
        J --> M["ChunkManager<br/>(memória)"]
        N --> M
        Q["pergunta"] --> QE["Embedder.encode"]
        QE --> S["search<br/>dense + sparse + RRF"]
        M --> S
        S --> API["POST /api/search<br/>chunks + scores"]
    end

    subgraph GEN["Componente generativo"]
        J --> X["scripts/extract.py<br/>chunks de tabela"]
        X --> LLM["LLMClient<br/>Ollama ou Anthropic"]
        LLM --> V["locate + parse_value"]
        V --> R["data/extracted/&lt;modelo&gt;/*.jsonl"]
    end
```

Hoje a extração lê os chunks direto do JSONL (todos os chunks de tabela), sem
passar pela busca. Ligar busca e geração numa mesma requisição é o objetivo do
`POST /api/query`, que ainda está em planejamento.

## Decisões principais

| Decisão | Escolha atual | Por quê |
|---|---|---|
| Parser | PyMuPDF (via `PyMuPDFLoader` do LangChain), tabelas em markdown | Rápido, sem serviço externo, extrai tabelas. A comparação com Docling, GROBID e Marker prevista no README não foi feita. |
| Unidade de chunk | Seção (prosa) e tabela, separadas | Tabela é onde estão os valores; a seção diferencia valor medido (Results) de citado (Introduction). |
| Modelo de embedding | `BAAI/bge-m3`, local | Um único modelo dá vetor denso (semântico) e pesos lexicais (termos exatos), e é multilíngue (o corpus mistura inglês e português). |
| Busca lexical | Pesos esparsos do bge-m3, não BM25 | Mesmo tokenizer e mesma passada do modelo denso; dispensa um índice BM25 separado. |
| Fusão | Reciprocal Rank Fusion, `k = 60` | Os scores denso e esparso têm escalas diferentes; o RRF usa só a posição e não exige calibrar pesos. |
| Armazenamento | Arquivos (`.jsonl` + `.npz`) e numpy em memória | O corpus atual tem 707 chunks; uma multiplicação matriz-vetor basta. |
| LLM | Protocolo `LLMClient` com dois provedores: Ollama (padrão) e Anthropic | Escolha no boot, sem mudar o código de quem chama. |
| Confiança nos números | O código, não o LLM, garante proveniência e presença literal do número | Defesa contra valores inventados (ver [07-extracao.md](07-extracao.md)). |

## Dados em disco

Tudo fica em `<data>`, que é `data/` na raiz do repositório ou o caminho de
`RPA_DATA_DIR`. No Docker, `./data` é montado como volume em `/app/data`.

```
data/
├── raw_pdfs/<doc>.pdf          entrada da ingestão
├── parsed/<doc>.jsonl          um chunk por linha: {"text": ..., "metadata": {...}}
├── embeddings/<doc>.npz        vetores bge-m3, na mesma ordem do .jsonl
├── extracted/<modelo>/<doc>.jsonl   registros da extração (um Record por linha)
└── gold/                       reservado para o gold set (ainda vazio)
```

O `doc_id` de um documento é o nome do PDF sem extensão. Ele liga os três
arquivos e prefixa os `chunk_id` (`<doc_id>:p<n>` para prosa e `<doc_id>:t<n>`
para tabela).

## Estado do corpus

Contagem de `data/parsed/` em 2026-11-29 (a pasta não é versionada no git):

| Documento | Chunks |
|---|---|
| `371-DISSERT-Mario-Florencio-2021` | 562 |
| `d41d8cd98f…Buzios field` | 40 |
| `Multiple response nonlinear regression…` | 37 |
| `127120210728120616vasquez_21` | 33 |
| `PBPV7Q89BN` | 17 |
| `0GKQNBWLG8` | 13 |
| `AZRKQ7L68L` | 5 |
| **Total** | **707** (674 de prosa, 33 de tabela) |

Uma dissertação concentra 80% dos chunks. As métricas de recuperação, quando
existirem, precisam levar isso em conta.

## Mapa de módulos

```
backend/app/
├── main.py                 create_app + lifespan (carrega LLM, chunks, bge-m3)
├── api/__init__.py         register_routers
├── routers/                health.py, search.py, ingestion.py
├── schemas/                search.py, ingestion.py, record.py (Pydantic)
├── core/chunk.py           ChunkManager (índice em memória) e data_dir()
├── ingestion/              parse.py, chunk.py, embed.py, pipeline.py, jobs.py
├── retrieval/search.py     busca dense / sparse / hybrid
├── extraction/             llm.py, extract.py, locate.py
├── generation/context.py   (em andamento) contexto para /api/query
└── validation/             (vazio) validação de unidade e faixa física
```

## Em andamento e próximos passos

Nada abaixo funciona de ponta a ponta hoje.

- **Resposta gerada (`POST /api/query`).** O plano está no
  [PRD rag-query](../prd/prd-rag-query.md), em rascunho. Há código não commitado:
  - `backend/app/generation/context.py`: monta o contexto numerado [1..n]
    dentro de um orçamento de caracteres (`RPA_QUERY_CONTEXT_CHARS`, padrão 16 000);
  - em `llm.py`, as exceções `LLMConnectionError`, `LLMTimeoutError` e
    `LLMInvalidResponseError`, e o `num_ctx` configurável (`RPA_LLM_NUM_CTX`).

  Ainda não existem o router, o prompt nem a validação das citações.
- **Validação física** (unidade e faixa plausível): a pasta `backend/app/validation/`
  existe, mas está vazia.
- **Rerank** dos candidatos: não implementado.
- **Gold set e avaliação** (recall@k da busca, precisão e recall da extração):
  `data/gold/` está vazio.
- **Frontend ligado à API:** o frontend Vue usa dados de exemplo
  (`frontend/src/api/mock.ts`). O proxy `/api` do Vite já aponta para o backend.

## Divergências com o README da raiz

O README descreve a abordagem *inicial*. Onde o código seguiu outro caminho:

| README | Implementado |
|---|---|
| Parsing com Docling, GROBID ou Marker | PyMuPDF via LangChain |
| Busca híbrida vetor + BM25 | Vetor denso + pesos esparsos do bge-m3. O pacote `rank-bm25` está no extra `retrieval` do `pyproject.toml`, mas nenhum código o usa. |
| Rerank antes da extração | Não existe |
| PostgreSQL + pgvector | Arquivos em `data/` e numpy em memória |
| Docker Compose com `frontend`, `backend`, `postgres` | Só `backend` e `frontend` |
| Validação de unidade e faixa física | Não existe; há só a checagem de presença literal (`locate`) |
