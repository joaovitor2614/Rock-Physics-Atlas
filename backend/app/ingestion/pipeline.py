"""Pipeline de ingestão: PDF -> páginas -> chunks -> embeddings.

Pastas, todas dentro de <data> (`data/` na raiz ou RPA_DATA_DIR; no Docker é o
volume /app/data):
    <data>/raw_pdfs/<doc>.pdf       entrada
    <data>/parsed/<doc>.jsonl       um chunk por linha (texto + metadados)
    <data>/embeddings/<doc>.npz     vetores bge-m3 (denso + esparso), mesma ordem

Etapas, usadas pelos endpoints de /api/ingestion:
    chunk_documents   parse + chunking (grava os .jsonl)
    embed_documents   embedding dos .jsonl já gravados (grava os .npz)
    ingest            as duas em sequência

Documentos cujo chunking não mudou desde o último embedding não são re-embedados
(o fingerprint do .npz bate), a menos que `force=True`.
"""
from __future__ import annotations

import json
import logging
import time
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from langchain_core.documents import Document

from app.core.chunk import data_dir
from app.ingestion import embed
from app.ingestion.chunk import chunk_pages
from app.ingestion.parse import parse_pdf
from app.retrieval.search import QueryEncoder

log = logging.getLogger(__name__)

EmbeddingStatus = Literal["embedded", "cached", "skipped"]


class DocumentNotFoundError(LookupError):
    """Algum documento pedido não existe (ou não há nenhum para processar)."""


@dataclass
class DocumentReport:
    doc_id: str
    chunks: int
    types: dict[str, int] = field(default_factory=dict)
    pages: int | None = None  # só quando o PDF foi lido nesta execução
    embedding: EmbeddingStatus = "skipped"
    seconds: float = 0.0


OnDocument = Callable[[DocumentReport], None]


@dataclass(frozen=True)
class Paths:
    root: Path

    @classmethod
    def of(cls, root: Path | None = None) -> Paths:
        return cls(root or data_dir())

    @property
    def raw(self) -> Path:
        return self.root / "raw_pdfs"

    @property
    def parsed(self) -> Path:
        return self.root / "parsed"

    @property
    def embeddings(self) -> Path:
        return self.root / "embeddings"


def _select(available: dict[str, Path], doc_ids: Sequence[str] | None, where: Path) -> list[Path]:
    if doc_ids is None:
        if not available:
            raise DocumentNotFoundError(f"nenhum documento em {where}")
        return [available[k] for k in sorted(available)]
    missing = [d for d in doc_ids if d not in available]
    if missing:
        raise DocumentNotFoundError(f"documentos não encontrados em {where}: {', '.join(missing)}")
    return [available[d] for d in dict.fromkeys(doc_ids)]


def select_pdfs(paths: Paths, doc_ids: Sequence[str] | None = None) -> list[Path]:
    return _select({p.stem: p for p in paths.raw.glob("*.pdf")}, doc_ids, paths.raw)


def select_parsed(paths: Paths, doc_ids: Sequence[str] | None = None) -> list[Path]:
    return _select({p.stem: p for p in paths.parsed.glob("*.jsonl")}, doc_ids, paths.parsed)


def write_chunks(chunks: Sequence[Document], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for c in chunks:
            f.write(json.dumps({"text": c.page_content, "metadata": c.metadata}, ensure_ascii=False) + "\n")


def read_chunks(path: Path) -> list[Document]:
    with path.open(encoding="utf-8") as f:
        return [
            Document(page_content=d["text"], metadata=d["metadata"])
            for d in map(json.loads, filter(str.strip, f))
        ]


def _report(doc_id: str, chunks: Sequence[Document], **kw) -> DocumentReport:
    types = Counter(c.metadata.get("type") for c in chunks)
    return DocumentReport(doc_id=doc_id, chunks=len(chunks), types=dict(types), **kw)


def _chunk_one(pdf: Path, paths: Paths) -> tuple[list[Document], int]:
    pages = parse_pdf(pdf)
    chunks = chunk_pages(pages)
    write_chunks(chunks, paths.parsed / f"{pdf.stem}.jsonl")
    return chunks, len(pages)


def _embed_one(doc_id: str, chunks: Sequence[Document], encoder: QueryEncoder, paths: Paths, force: bool) -> EmbeddingStatus:
    out = paths.embeddings / f"{doc_id}.npz"
    fp = embed.fingerprint([embed.embedding_text(c) for c in chunks])
    if not force and embed.is_up_to_date(out, fp):
        return "cached"
    embed.embed_chunks(chunks, encoder, out)
    return "embedded"


def chunk_documents(
    root: Path | None = None,
    doc_ids: Sequence[str] | None = None,
    on_document: OnDocument | None = None,
) -> list[DocumentReport]:
    """Parse + chunking dos PDFs de <data>/raw_pdfs; grava <data>/parsed."""
    paths = Paths.of(root)
    reports = []
    for pdf in select_pdfs(paths, doc_ids):
        t0 = time.perf_counter()
        chunks, n_pages = _chunk_one(pdf, paths)
        r = _report(pdf.stem, chunks, pages=n_pages, seconds=time.perf_counter() - t0)
        log.info("chunking %s: %d páginas, %d chunks", r.doc_id, n_pages, r.chunks)
        reports.append(r)
        if on_document:
            on_document(r)
    return reports


def embed_documents(
    encoder: QueryEncoder,
    root: Path | None = None,
    doc_ids: Sequence[str] | None = None,
    force: bool = False,
    on_document: OnDocument | None = None,
) -> list[DocumentReport]:
    """Embedding dos chunks já gravados em <data>/parsed; grava <data>/embeddings."""
    paths = Paths.of(root)
    reports = []
    for jsonl in select_parsed(paths, doc_ids):
        t0 = time.perf_counter()
        chunks = read_chunks(jsonl)
        status = _embed_one(jsonl.stem, chunks, encoder, paths, force)
        r = _report(jsonl.stem, chunks, embedding=status, seconds=time.perf_counter() - t0)
        log.info("embedding %s: %d chunks (%s)", r.doc_id, r.chunks, status)
        reports.append(r)
        if on_document:
            on_document(r)
    return reports


def ingest(
    encoder: QueryEncoder,
    root: Path | None = None,
    doc_ids: Sequence[str] | None = None,
    force: bool = False,
    on_document: OnDocument | None = None,
) -> list[DocumentReport]:
    """Fluxo completo, documento por documento: parse, chunking e embedding."""
    paths = Paths.of(root)
    reports = []
    for pdf in select_pdfs(paths, doc_ids):
        t0 = time.perf_counter()
        chunks, n_pages = _chunk_one(pdf, paths)
        status = _embed_one(pdf.stem, chunks, encoder, paths, force)
        r = _report(pdf.stem, chunks, pages=n_pages, embedding=status, seconds=time.perf_counter() - t0)
        log.info("ingestão %s: %d páginas, %d chunks (%s)", r.doc_id, n_pages, r.chunks, status)
        reports.append(r)
        if on_document:
            on_document(r)
    return reports
