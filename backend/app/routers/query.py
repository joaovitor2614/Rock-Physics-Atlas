"""POST /api/query: recupera os chunks e gera a resposta com o LLM do boot."""
from __future__ import annotations

import time

from fastapi import APIRouter, HTTPException, Request
from fastapi.concurrency import run_in_threadpool

from app.extraction.llm import LLMConnectionError, LLMError, LLMTimeoutError
from app.generation.answer import generate
from app.generation.context import build_context
from app.retrieval.search import search
from app.routers.search import to_chunk_hit
from app.schemas.query import Citation, QueryRequest, QueryResponse, Timings

router = APIRouter(prefix="/api", tags=["query"])

_RESPONSES = {
    502: {"description": "O LLM respondeu fora do schema"},
    503: {"description": "LLM indisponível (ex.: Ollama fora do ar)"},
    504: {"description": "O LLM não respondeu a tempo"},
}


def _status_for(error: LLMError) -> int:
    if isinstance(error, LLMTimeoutError):
        return 504
    if isinstance(error, LLMConnectionError):
        return 503
    return 502


@router.post("/query", response_model=QueryResponse, responses=_RESPONSES)
async def query(req: QueryRequest, request: Request) -> QueryResponse:
    state = request.app.state
    question = req.query.strip()
    if not question:
        raise HTTPException(422, "query vazia")

    t0 = time.perf_counter()
    # Busca (encode do bge-m3) e geração são síncronas e pesadas: fora do event loop.
    hits = await run_in_threadpool(
        search,
        state.chunks,
        state.encoder,
        question,
        k=req.k,
        mode=req.mode,
        doc_ids=req.doc_ids,
        types=req.types,
    )
    context = build_context(hits)
    t1 = time.perf_counter()
    try:
        gen = await run_in_threadpool(generate, question, context, state.llm)
    except LLMError as e:
        raise HTTPException(_status_for(e), str(e)) from e
    t2 = time.perf_counter()

    return QueryResponse(
        query=question,
        answer=gen.answer,
        insufficient_context=gen.insufficient_context,
        citations=[
            Citation(
                n=n,
                chunk_id=h.chunk_id,
                doc_id=h.metadata["doc_id"],
                source_file=h.metadata.get("source_file"),
                page=h.metadata.get("page"),
                section=h.metadata.get("section"),
                caption=h.metadata.get("caption"),
            )
            for n, h in gen.citations
        ],
        unverified_numbers=gen.unverified_numbers,
        warnings=gen.warnings,
        hits=[to_chunk_hit(r, h) for r, h in enumerate(context.hits, start=1)],
        provider=state.llm.provider,
        model=state.llm.model,
        timings=Timings(search_ms=round((t1 - t0) * 1000, 1), generation_ms=round((t2 - t1) * 1000, 1)),
    )
