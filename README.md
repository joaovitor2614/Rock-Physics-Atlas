<h1>
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="frontend/assets/logos/testemunho-lockup-dark.svg">
    <img src="frontend/assets/logos/testemunho-lockup.svg" alt="RockPhys Atlas" height="72">
  </picture>
</h1>

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Pydantic](https://img.shields.io/badge/Pydantic-v2-E92063?logo=pydantic&logoColor=white)
![PyTorch](https://img.shields.io/badge/PyTorch-EE4C2C?logo=pytorch&logoColor=white)
![Vue.js](https://img.shields.io/badge/Vue.js-3-4FC08D?logo=vuedotjs&logoColor=white)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)
![Vite](https://img.shields.io/badge/Vite-646CFF?logo=vite&logoColor=white)
![Node.js](https://img.shields.io/badge/Node.js-24-5FA04E?logo=nodedotjs&logoColor=white)
![Ollama](https://img.shields.io/badge/Ollama-local_LLM-000000?logo=ollama&logoColor=white)
![Docker](https://img.shields.io/badge/Docker_Compose-2496ED?logo=docker&logoColor=white)

> Questions and answers over rock physics papers, with citations to the source excerpts.

**Status:** proof of concept.

## What it does

You ask a question; the system retrieves the most relevant excerpts (chunks) from the
PDFs in the corpus and asks a local LLM to answer based on them.

## The answer is generated text, not structured data

The project **does not return structured records** (for example, a table of Vp, Vs,
density and porosity). The answer is **free text written by the LLM**, with `[n]`
markers pointing to the excerpts used.

The prompt sent to the model has two parts:

- **System prompt:** instructs the model to answer **using only the retrieved excerpts**,
  not its own knowledge, to cite them, to copy numbers and units exactly as written and
  to say so when the context is insufficient.
- **User prompt:** the numbered excerpts and the question.

The text is delivered inside a JSON response (`POST /api/query`):

| Field | Content |
|---|---|
| `query` | the question |
| `answer` | text from the LLM, with `[n]` markers |
| `citations` | document, page, section and caption for each `[n]` |
| `insufficient_context` | the excerpts do not fully answer the question |
| `unverified_numbers` | numbers in the answer not found in the cited excerpts |
| `warnings` | alerts raised by the checks |
| `hits` | excerpts sent to the LLM as context |
| `model`, `timings` | model used and elapsed times |

> **Note:** the system prompt reduces, but **does not eliminate**, the risk of the model
> making mistakes or using its own knowledge. Check values against the cited excerpts.

### Streaming

`POST /api/query/stream` takes the same body and answers with Server-Sent Events, so the
text shows up while the model is still writing (this is what the chat uses):

| Event | Data |
|---|---|
| `context` | retrieved excerpts, sent before generation starts |
| `delta` | next piece of the answer, **not yet checked** |
| `reset` | the model returned invalid JSON: discard the text, a retry follows |
| `done` | the same response as `POST /api/query`, with citations and checks |
| `error` | `status` and `detail`, if generation fails |

```bash
curl -N -X POST http://localhost:8000/api/query/stream -H "Content-Type: application/json" -d '{"query":"gassmann"}'
```

Closing the connection stops the generation.

## Architecture

```mermaid
flowchart LR
    U[Browser] --> F

    subgraph DC[Docker Compose]
        F["frontend<br/>Vue 3 + Vite :5173"] -->|/api proxy| B["backend<br/>FastAPI :8000"]
    end

    B --> D[("./data<br/>PDFs, chunks, embeddings")]
    B --> H[("hf-cache volume<br/>bge-m3 weights")]
    B -->|"/api/chat"| O["Ollama on the host :11434"]
```

| Component | Technology | Role |
|---|---|---|
| `frontend` | Vue 3, TypeScript, Vite (dev server) | chat and panel with articles and excerpts |
| `backend` | Python 3.12, FastAPI (CPU only in Docker) | ingestion, retrieval and generation |
| Retrieval | `bge-m3` (dense + sparse) fused with RRF | in-memory index, no database |
| LLM | Ollama (default `qwen3:14b`) | runs **outside** Docker |

### Flow

- **Ingestion:** PDF → parsing (PyMuPDF) → chunks (`data/parsed`) → embeddings (`data/embeddings`).
- **Query:** question → hybrid search → context → LLM → citation and number checks.

### Endpoints

| Route | Purpose |
|---|---|
| `GET /api/health` | service status |
| `POST /api/search` | retrieval only |
| `POST /api/query` | retrieval + LLM answer |
| `POST /api/query/stream` | the same, streamed (Server-Sent Events) |
| `POST /api/ingestion` | full ingestion (background job) |
| `POST /api/ingestion/chunking` | parsing and chunking only |
| `POST /api/ingestion/embedding` | embeddings only (background job) |
| `GET /api/ingestion/jobs/{job_id}` | job progress |

## Getting started

### Prerequisites

- Docker with Docker Compose.
- [Ollama](https://ollama.com) running locally, with the model pulled, reachable at the
  URL set in the environment variable.

### 1. Start the model

```bash
ollama pull qwen3:14b
ollama serve            # not needed if Ollama is already running
```

### 2. Configure the environment

```bash
cp .env.example .env
```

| Variable | Default | Purpose |
|---|---|---|
| `DOCKER_OLLAMA_HOST` | `http://host.docker.internal:11434` | Ollama URL as seen from the backend container |
| `OLLAMA_HOST` | `http://localhost:11434` | Ollama URL when running the backend without Docker |
| `RPA_LLM_MODEL` | `qwen3:14b` | model name |
| `RPA_LLM_NUM_CTX` | `16384` | context window, in tokens |
| `RPA_QUERY_CONTEXT_CHARS` | `16000` | context budget, in characters |

On Linux, Ollama must accept connections coming from the container
(e.g. `OLLAMA_HOST=0.0.0.0 ollama serve`).

### 3. Start the application

```bash
docker compose up --build
```

- Frontend: http://localhost:5173
- API docs (Swagger): http://localhost:8000/docs

The first boot downloads `bge-m3` (~2 GB) and may take a while.

### 4. Ingest the documents

Put your PDFs in `data/raw_pdfs/` and run:

```bash
curl -X POST http://localhost:8000/api/ingestion -H "Content-Type: application/json" -d "{}"
```

The response includes a `job_id`. Follow it at `GET /api/ingestion/jobs/{job_id}`.
On PowerShell, use `curl.exe` or Swagger.

## Tests

Requires [uv](https://docs.astral.sh/uv/).

```bash
uv run --extra retrieval pytest backend/tests -q
```

## Limitations

- Table parsing may fail; values shown only in figures are not read.
- The backend in Docker runs on CPU only.
- The chat has no memory: each question is independent.

## Motivation

Rock physics values are scattered across many papers. The goal is to make them easier
to look up, keeping each statement linked to its source.

## Documentation

Implementation details (in Portuguese) are in [`docs/RAG`](docs/RAG/README.md).
