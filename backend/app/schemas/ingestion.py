"""Schemas da API de ingestão (/api/ingestion)."""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

_DOC_IDS = Field(
    None,
    min_length=1,
    description="Nomes dos arquivos sem extensão (ex.: PBPV7Q89BN). Omitido: todos.",
)


class ChunkingRequest(BaseModel):
    # Sem exemplo explícito, o Swagger (/docs) sugere doc_ids=["string"] -> 404.
    model_config = ConfigDict(json_schema_extra={"examples": [{}]})

    doc_ids: list[str] | None = _DOC_IDS


class IngestionRequest(BaseModel):
    model_config = ConfigDict(json_schema_extra={"examples": [{"force_embed": False}]})

    doc_ids: list[str] | None = _DOC_IDS
    force_embed: bool = Field(False, description="Re-embeda mesmo se os chunks não mudaram")


class DocumentReport(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    doc_id: str
    chunks: int
    types: dict[str, int]
    pages: int | None = Field(description="Só quando o PDF foi lido (chunking/ingestão)")
    embedding: Literal["embedded", "cached", "skipped"]
    seconds: float


class ChunkingResponse(BaseModel):
    documents: list[DocumentReport]
    total_chunks: int


class IngestionJob(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    job_id: str
    kind: Literal["ingestion", "embedding"]
    status: Literal["pending", "running", "succeeded", "failed"]
    doc_ids: list[str] | None
    force_embed: bool
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    error: str | None
    documents: list[DocumentReport] = Field(description="Documentos já concluídos")
