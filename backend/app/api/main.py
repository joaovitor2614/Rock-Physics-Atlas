"""API HTTP do rockphys-atlas.

Rodar (da raiz do repositório, com o extra de retrieval instalado):
    uv sync --extra retrieval
    uv run uvicorn app.main:app --app-dir backend --reload

O frontend (Vite) faz proxy de /api para http://localhost:8000.
Documentação interativa: http://localhost:8000/docs
"""
from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field

from app.retrieval.search import ChunkIndex, QueryEncoder

ROOT = Path(__file__).resolve().parents[3]
PARSED_DIR = ROOT / "data" / "parsed"
EMB_DIR = ROOT / "data" / "embeddings"

log = logging.getLogger(__name__)


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, description="Pergunta ou termos de busca")
    k: int = Field(8, ge=1, le=50, description="Quantos chunks devolver")
    mode: Literal["hybrid", "dense", "sparse"] = "hybrid"
    doc_ids: list[str] | None = Field(None, description="Restringe a esses documentos")
    types: list[Literal["text", "table"]] | None = Field(None, description="Restringe ao tipo de chunk")


class ChunkHit(BaseModel):
    rank: int
    chunk_id: str
    doc_id: str
    source_file: str | None
    page: int | None
    type: str | None
    section: str | None
    caption: str | None
    text: str
    score: float = Field(description="RRF no modo hybrid; o próprio score nos outros modos")
    dense_score: float
    sparse_score: float
    dense_rank: int | None
    sparse_rank: int | None


class SearchResponse(BaseModel):
    query: str
    mode: str
    total_chunks: int
    hits: list[ChunkHit]


def create_app(index: ChunkIndex | None = None, encoder: QueryEncoder | None = None) -> FastAPI:
    """`index` e `encoder` podem ser injetados (testes); senão, carregados no startup."""

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.index = index if index is not None else ChunkIndex.load(PARSED_DIR, EMB_DIR)
        log.info("índice: %d chunks de %d documentos", len(app.state.index), len(app.state.index.doc_ids))
        if encoder is not None:
            app.state.encoder = encoder
        else:
            from app.ingestion.embed import Embedder

            app.state.encoder = Embedder()
            log.info("bge-m3 carregado em %s", app.state.encoder.device)
        yield

    app = FastAPI(title="rockphys-atlas", lifespan=lifespan)

    @app.get("/api/health")
    def health(request: Request) -> dict[str, Any]:
        idx: ChunkIndex = request.app.state.index
        return {"status": "ok", "chunks": len(idx), "documents": idx.doc_ids}

    @app.post("/api/search", response_model=SearchResponse)
    async def search(req: SearchRequest, request: Request) -> SearchResponse:
        idx: ChunkIndex = request.app.state.index
        query = req.query.strip()
        if not query:
            raise HTTPException(422, "query vazia")
        # O encode do bge-m3 é síncrono e pesado: fora do event loop.
        hits = await run_in_threadpool(
            idx.search,
            request.app.state.encoder,
            query,
            k=req.k,
            mode=req.mode,
            doc_ids=req.doc_ids,
            types=req.types,
        )
        return SearchResponse(
            query=query,
            mode=req.mode,
            total_chunks=len(idx),
            hits=[
                ChunkHit(
                    rank=r,
                    chunk_id=h.chunk_id,
                    doc_id=h.metadata["doc_id"],
                    source_file=h.metadata.get("source_file"),
                    page=h.metadata.get("page"),
                    type=h.metadata.get("type"),
                    section=h.metadata.get("section"),
                    caption=h.metadata.get("caption"),
                    text=h.text,
                    score=h.score,
                    dense_score=h.dense_score,
                    sparse_score=h.sparse_score,
                    dense_rank=h.dense_rank,
                    sparse_rank=h.sparse_rank,
                )
                for r, h in enumerate(hits, start=1)
            ],
        )

    return app
