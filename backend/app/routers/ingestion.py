"""/api/ingestion: chunking e embedding dos PDFs em <data>/raw_pdfs.

    POST /api/ingestion               fluxo completo, em background -> 202 + job
    POST /api/ingestion/chunking      parse + chunking, síncrono    -> 200 + relatório
    POST /api/ingestion/embedding     embedding, em background      -> 202 + job
    GET  /api/ingestion/jobs/{id}     estado e progresso de um job

Quando um job termina com sucesso, os chunks da busca são recarregados. O
chunking sozinho não recarrega: os chunks novos ainda não têm embeddings e
sairiam da busca (ver ChunkManager.load) até o próximo /embedding.
"""
from __future__ import annotations

from collections.abc import Callable

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request
from starlette.datastructures import State

from app.core.chunk import ChunkManager
from app.core.exceptions.ingestion.exceptions import DocumentNotFoundError, IngestionBusyError
from app.ingestion import pipeline
from app.ingestion.jobs import Job, JobKind
from app.schemas.ingestion import (
    ChunkingRequest,
    ChunkingResponse,
    DocumentReport,
    IngestionJob,
    IngestionRequest,
)

router = APIRouter(prefix="/api/ingestion", tags=["ingestion"])

_RESPONSES = {404: {"description": "Documento não encontrado"}, 409: {"description": "Ingestão em andamento"}}


def _to_schema(job: Job) -> IngestionJob:
    # A validação copia job.documents, que a thread do job continua anexando.
    return IngestionJob.model_validate(job)


def _check_docs(select: Callable[..., object], state: State, doc_ids: list[str] | None) -> None:
    try:
        select(pipeline.Paths.of(state.data_dir), doc_ids)
    except DocumentNotFoundError as e:
        raise HTTPException(404, str(e)) from e


def _start_job(
    state: State, background: BackgroundTasks, kind: JobKind, req: IngestionRequest,
    work: Callable[[pipeline.OnDocument], list[pipeline.DocumentReport]],
) -> IngestionJob:
    try:
        job = state.jobs.create(kind, req.doc_ids, req.force_embed)
    except IngestionBusyError as e:
        raise HTTPException(409, str(e)) from e

    def reload() -> None:
        # Troca atômica: buscas em andamento seguem com a referência antiga.
        state.chunks = ChunkManager.load(state.data_dir)

    background.add_task(state.jobs.run, job, work, reload)
    return _to_schema(job)


@router.post("", status_code=202, response_model=IngestionJob, responses=_RESPONSES)
def start_ingestion(req: IngestionRequest, request: Request, background: BackgroundTasks) -> IngestionJob:
    """Parse, chunking e embedding dos PDFs, em background."""
    state = request.app.state
    _check_docs(pipeline.select_pdfs, state, req.doc_ids)
    return _start_job(
        state, background, "ingestion", req,
        lambda cb: pipeline.ingest(state.encoder, state.data_dir, req.doc_ids, req.force_embed, cb),
    )


@router.post("/chunking", response_model=ChunkingResponse, responses=_RESPONSES)
def run_chunking(req: ChunkingRequest, request: Request) -> ChunkingResponse:
    """Parse e chunking (rápido, síncrono). Não altera os chunks da busca."""
    state = request.app.state
    try:
        with state.jobs.exclusive("chunking"):
            reports = pipeline.chunk_documents(state.data_dir, req.doc_ids)
    except IngestionBusyError as e:
        raise HTTPException(409, str(e)) from e
    except DocumentNotFoundError as e:
        raise HTTPException(404, str(e)) from e
    return ChunkingResponse(
        documents=[DocumentReport.model_validate(r) for r in reports],
        total_chunks=sum(r.chunks for r in reports),
    )


@router.post("/embedding", status_code=202, response_model=IngestionJob, responses=_RESPONSES)
def start_embedding(req: IngestionRequest, request: Request, background: BackgroundTasks) -> IngestionJob:
    """Embedding dos chunks já gravados em <data>/parsed, em background."""
    state = request.app.state
    _check_docs(pipeline.select_parsed, state, req.doc_ids)
    return _start_job(
        state, background, "embedding", req,
        lambda cb: pipeline.embed_documents(state.encoder, state.data_dir, req.doc_ids, req.force_embed, cb),
    )


@router.get("/jobs/{job_id}", response_model=IngestionJob, responses={404: {"description": "Job não encontrado"}})
def get_job(job_id: str, request: Request) -> IngestionJob:
    job = request.app.state.jobs.get(job_id)
    if job is None:
        raise HTTPException(404, f"job {job_id} não encontrado")
    return _to_schema(job)
