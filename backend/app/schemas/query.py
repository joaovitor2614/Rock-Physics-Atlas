"""Schemas de POST /api/query (resposta gerada com contexto recuperado)."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.search import ChunkHit


class QueryRequest(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [{"query": "Qual a velocidade Vp de arenitos saturados com salmoura?", "k": 6}]
        }
    )

    query: str = Field(min_length=1, description="Pergunta sobre o corpus")
    k: int = Field(6, ge=1, le=12, description="Quantos chunks recuperar para o contexto")
    mode: Literal["hybrid", "dense", "sparse"] = "hybrid"
    doc_ids: list[str] | None = Field(None, description="Restringe a esses documentos")
    types: list[Literal["text", "table"]] | None = Field(None, description="Restringe ao tipo de chunk")


class Citation(BaseModel):
    n: int = Field(description="Número usado na resposta: [n]")
    chunk_id: str
    doc_id: str
    source_file: str | None
    page: int | None
    section: str | None
    caption: str | None


class Timings(BaseModel):
    search_ms: float
    generation_ms: float


class QueryResponse(BaseModel):
    query: str
    answer: str = Field(description="Resposta com marcadores [n] que remetem a `citations`")
    insufficient_context: bool = Field(description="true se os trechos não respondem a pergunta")
    citations: list[Citation]
    unverified_numbers: list[str] = Field(
        description="Números da resposta que não aparecem literalmente nos trechos citados"
    )
    warnings: list[str]
    hits: list[ChunkHit] = Field(description="Chunks enviados como contexto; o rank é o [n] da resposta")
    model: str
    timings: Timings


# --- eventos de POST /api/query/stream (o evento `done` leva a QueryResponse) ---


class StreamContext(BaseModel):
    """Evento `context`: a busca terminou e a geração vai começar."""

    query: str
    model: str
    hits: list[ChunkHit] = Field(description="Chunks enviados como contexto; o rank é o [n] da resposta")
    search_ms: float


class StreamDelta(BaseModel):
    """Evento `delta`: pedaço novo do texto, ainda não verificado."""

    text: str


class StreamReset(BaseModel):
    """Evento `reset`: descartar o texto recebido; vem uma nova tentativa."""

    reason: str


class StreamError(BaseModel):
    """Evento `error`: a geração falhou."""

    status: int = Field(description="Status HTTP equivalente ao de /api/query")
    detail: str
