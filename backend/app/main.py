"""Aplicação FastAPI do rockphys-atlas.

Rodar (da raiz do repositório):
    uv sync --extra retrieval
    uv run python backend/run.py --llm-provider local        # ou anthropic
    # equivalente: RPA_LLM_PROVIDER=local uv run uvicorn app.main:app --app-dir backend

Com Docker: ver docker-compose.yml na raiz.
Documentação interativa: http://localhost:8000/docs
"""
from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI

from app.api import register_routers
from app.core.chunk import ChunkManager, data_dir
from app.extraction.llm import LLMClient, create_llm_client
from app.ingestion.jobs import JobManager
from app.retrieval.search import QueryEncoder

log = logging.getLogger(__name__)


def create_app(
    chunks: ChunkManager | None = None,
    encoder: QueryEncoder | None = None,
    llm: LLMClient | None = None,
    data_root: Path | None = None,
) -> FastAPI:
    """Dependências podem ser injetadas (testes); senão, são criadas no startup."""

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        # O LLM vem primeiro: configuração inválida (ex.: provedor anthropic sem
        # ANTHROPIC_API_KEY) derruba o boot antes de carregar o bge-m3.
        app.state.llm = llm if llm is not None else create_llm_client()
        log.info("LLM: %s (%s)", app.state.llm.provider, app.state.llm.model)

        # PDFs, chunks e embeddings (ver app.ingestion.pipeline).
        app.state.data_dir = data_root or data_dir()
        app.state.jobs = JobManager()
        app.state.chunks = chunks if chunks is not None else ChunkManager.load(app.state.data_dir)
        log.info("chunks: %d de %d documentos", len(app.state.chunks), len(app.state.chunks.doc_ids))

        if encoder is not None:
            app.state.encoder = encoder
        else:
            from app.ingestion.embed import Embedder

            app.state.encoder = Embedder()
            log.info("bge-m3 carregado em %s", app.state.encoder.device)
        yield

    app = FastAPI(title="rockphys-atlas", lifespan=lifespan)
    register_routers(app)
    return app


def _default_app() -> FastAPI:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    return create_app()


# Usado pelo uvicorn (`app.main:app`). Nada pesado roda no import: o
# carregamento acontece no lifespan, então importar o módulo nos testes é barato.
app = _default_app()
