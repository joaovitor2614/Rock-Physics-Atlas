# 9. Operação: boot, Docker, configuração e testes

Código: `backend/app/main.py`, `backend/run.py`, `backend/app/api/__init__.py`,
`backend/Dockerfile`, `docker-compose.yml`, `.env.example`

## Boot do backend (`create_app` e lifespan)

`create_app(chunks=None, encoder=None, llm=None, data_root=None)` monta o app.
Cada dependência pode ser injetada, como fazem os testes. Se não for, ela é criada
no startup, nesta ordem:

1. **LLM:** `create_llm_client()`. Vem primeiro para que uma configuração
   inválida (provedor desconhecido, ou `anthropic` sem chave) derrube o boot
   *antes* de carregar o bge-m3, que é lento.
2. **Pasta de dados:** `app.state.data_dir = data_root or data_dir()`.
3. **Jobs:** `app.state.jobs = JobManager()`.
4. **Índice:** `app.state.chunks = ChunkManager.load(data_dir)`.
5. **Encoder:** `app.state.encoder = Embedder()`, o bge-m3 das perguntas e dos
   jobs de embedding.

Nada pesado roda no import de `app.main`; tudo acontece no lifespan. Por isso
os testes importam o módulo sem custo.

`register_routers(app)` inclui os routers de `ROUTERS`: `health`, `search` e
`ingestion`. Para criar um endpoint novo, crie o router em `app/routers/` e
acrescente-o a essa tupla.

### Endpoints atuais

| Método e rota | Documento |
|---|---|
| `GET /api/health` | abaixo |
| `POST /api/search` | [05-busca.md](05-busca.md) |
| `POST /api/ingestion`, `/chunking`, `/embedding` e `GET /api/ingestion/jobs/{id}` | [08-ingestao-api.md](08-ingestao-api.md) |

A documentação interativa (Swagger) fica em `http://localhost:8000/docs`.

`GET /api/health` devolve:

```json
{"status": "ok", "chunks": 707, "documents": ["0GKQNBWLG8", "..."],
 "llm_provider": "local", "llm_model": "qwen3:14b"}
```

## Rodar localmente

```bash
uv sync --extra retrieval                                 # torch, FlagEmbedding, numpy
uv run python backend/run.py --llm-provider local         # Ollama (padrão)
uv run python backend/run.py --llm-provider anthropic     # exige ANTHROPIC_API_KEY
```

Flags do `backend/run.py`:

| Flag | Padrão | Efeito |
|---|---|---|
| `--llm-provider` | `RPA_LLM_PROVIDER` ou `local` | vira `RPA_LLM_PROVIDER` |
| `--llm-model` | padrão do provedor | vira `RPA_LLM_MODEL` |
| `--host` | `127.0.0.1` | — |
| `--port` | `8000` | — |
| `--reload` | desligado | reload do uvicorn |

No Windows e no Linux, o `pyproject.toml` instala o torch da build **cu128**
(GPU NVIDIA com driver CUDA 12.8 ou mais recente), que também roda em CPU.

## Docker

```bash
docker compose up --build                                 # LLM local (Ollama da máquina)
RPA_LLM_PROVIDER=anthropic docker compose up --build      # LLM da Anthropic
```

Também dá para definir as variáveis em um `.env` na raiz: copie o
`.env.example`. O `.env` está no `.gitignore`.

| Serviço | Porta | Detalhes |
|---|---|---|
| `backend` | 8000 | imagem `python:3.12-slim`, **só CPU**. O torch CUDA do `uv.lock` é trocado pela build CPU da mesma versão, e os pacotes `nvidia-*`, `cuda-*` e `triton` ficam de fora. |
| `frontend` | 5173 | servidor de desenvolvimento do Vite (hot reload), com `./frontend` montado e o proxy `/api` apontando para `http://backend:8000` |

Volumes do backend:

- `./data:/app/data`: PDFs, chunks, embeddings e extrações, os mesmos dentro e
  fora do container. Para ingerir um PDF novo, coloque-o em `data/raw_pdfs/`.
- `hf-cache:/cache/huggingface`: pesos do bge-m3, baixados só no primeiro boot.

O healthcheck consulta `/api/health` com `start_period` de 600 s, por causa do
download do modelo no primeiro boot. No modo local, o Ollama roda **fora** do
container e é acessado em `http://host.docker.internal:11434` (o compose mapeia
`host.docker.internal` com `extra_hosts`).

## Variáveis de ambiente

| Variável | Padrão | Uso |
|---|---|---|
| `RPA_LLM_PROVIDER` | `local` | `local` ou `anthropic` ([06-llm.md](06-llm.md)) |
| `RPA_LLM_MODEL` | `qwen3:14b` / `claude-sonnet-5-5` | modelo do LLM; vazia conta como ausente |
| `ANTHROPIC_API_KEY` | — | obrigatória com `anthropic`; sem ela, o boot falha |
| `OLLAMA_HOST` | `http://localhost:11434` (Docker: `http://host.docker.internal:11434`) | endereço do Ollama |
| `RPA_LLM_NUM_CTX` | `16384` | janela de contexto do Ollama *(em andamento, não commitada)* |
| `RPA_QUERY_CONTEXT_CHARS` | `16000` | orçamento de contexto do `/api/query` *(em andamento, não commitada)* |
| `RPA_DATA_DIR` | `data/` na raiz (Docker: `/app/data`) | pasta de dados ([04-indice.md](04-indice.md)) |
| `HF_HOME` | cache padrão do Hugging Face (Docker: `/cache/huggingface`) | pesos do bge-m3 |
| `VITE_API_PROXY` | `http://localhost:8000` (Docker: `http://backend:8000`) | destino do proxy `/api` do Vite |
| `VITE_USE_POLLING` | desligado (Docker: `1`) | polling de arquivos no Vite (bind mounts do Windows e do macOS não propagam eventos) |

## Testes

```bash
uv run --extra retrieval pytest backend/tests -q
```

Os testes rodam **sem Ollama, sem bge-m3 e sem rede**:

- o encoder é substituído por falsos determinísticos: `FakeEncoder` (vocabulário
  de brinquedo) e `FakeEmbedder` (derivado do texto);
- o LLM, por `FakeLLM`;
- o SDK da Anthropic, por um objeto falso;
- os PDFs são gerados com pymupdf dentro do teste;
- os dados ficam em `tmp_path`.

Todos são injetados em `create_app`.

| Arquivo | Cobre |
|---|---|
| `test_ingestion.py` | `parse.py`, todas as funções de `chunk.py`, gravação e leitura dos `.npz`, e `pipeline.py` |
| `test_embed.py` | `embedding_text`, `fingerprint`, `is_up_to_date` |
| `test_api.py` | `ChunkManager.load`, `/api/health`, `/api/search` (modos, filtros, 422) e boot com cada provedor |
| `test_ingestion_api.py` | endpoints de `/api/ingestion`: background, cache, 404, 409, 422, job com falha |
| `test_llm.py` | `create_llm_client`, `AnthropicClient` (payload, chave, `stop_reason`) |
| `test_extraction.py` | `locate`, `parse_value`, `extract_chunk` (proveniência e nova tentativa) |

Estado verificado em 2026-11-29: **86 testes passando**.
