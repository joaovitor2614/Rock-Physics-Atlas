"""Schemas da API de busca (POST /api/search, GET /api/health)."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class SearchRequest(BaseModel):
    # Exemplo do Swagger (/docs) sem doc_ids e types: o exemplo gerado
    # automaticamente vinha com doc_ids=["string"], que filtra todos os chunks.
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [{"query": "arenito saturado com salmoura, porosidade 25%", "k": 8, "mode": "hybrid"}]
        }
    )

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


class HealthResponse(BaseModel):
    status: Literal["ok"]
    chunks: int
    documents: list[str]
    llm_provider: str
    llm_model: str
