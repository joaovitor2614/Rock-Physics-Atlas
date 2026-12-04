"""Resposta gerada com o LLM do boot, sobre os chunks recuperados.

POST /api/query         devolve a resposta pronta, em JSON.
POST /api/query/stream  entrega a resposta aos poucos, em Server-Sent Events:
    context  (1)       trechos recuperados, antes da geração
    delta    (0..n)    pedaço novo do texto, ainda não verificado
    reset    (0..1)    o JSON veio inválido: descartar o texto
    done     (final)   a mesma QueryResponse de /api/query
    error    (final)   {status, detail}
"""
from __future__ import annotations

import logging
import time
from collections.abc import AsyncGenerator, Generator
from contextlib import closing

from fastapi import APIRouter, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from starlette.concurrency import iterate_in_threadpool
from starlette.types import Receive, Scope, Send

from app.core.exceptions.llm.exceptions import LLMConnectionError, LLMError, LLMTimeoutError
from app.extraction.llm import LLMClient
from app.generation.answer import Delta, Generation, Reset, generate, generate_stream
from app.generation.context import Context, build_context
from app.retrieval.search import search
from app.routers.search import to_chunk_hit
from app.schemas.query import (
    Citation,
    QueryRequest,
    QueryResponse,
    StreamContext,
    StreamDelta,
    StreamError,
    StreamReset,
    Timings,
)
from app.schemas.search import ChunkHit

log = logging.getLogger(__name__)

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


def _ms(since: float) -> float:
    return round((time.perf_counter() - since) * 1000, 1)


async def _retrieve(req: QueryRequest, request: Request) -> tuple[str, Context, float]:
    """Valida a pergunta, busca os chunks e monta o contexto: (pergunta, contexto, ms)."""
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
    return question, context, _ms(t0)


def _chunk_hits(context: Context) -> list[ChunkHit]:
    return [to_chunk_hit(r, h) for r, h in enumerate(context.hits, start=1)]


def _response(
    question: str, context: Context, gen: Generation, model: str, search_ms: float, generation_ms: float
) -> QueryResponse:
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
        hits=_chunk_hits(context),
        model=model,
        timings=Timings(search_ms=search_ms, generation_ms=generation_ms),
    )


@router.post("/query", response_model=QueryResponse, responses=_RESPONSES)
async def query(req: QueryRequest, request: Request) -> QueryResponse:
    llm = request.app.state.llm
    question, context, search_ms = await _retrieve(req, request)
    t0 = time.perf_counter()
    try:
        gen = await run_in_threadpool(generate, question, context, llm)
    except LLMError as e:
        raise HTTPException(_status_for(e), str(e)) from e
    return _response(question, context, gen, llm.model, search_ms, _ms(t0))


def _sse(event: str, data: BaseModel) -> str:
    # O JSON do Pydantic não tem quebras de linha: cabe numa única linha `data:`.
    return f"event: {event}\ndata: {data.model_dump_json()}\n\n"


def _events(question: str, context: Context, llm: LLMClient, search_ms: float) -> Generator[str, None, None]:
    yield _sse(
        "context",
        StreamContext(query=question, model=llm.model, hits=_chunk_hits(context), search_ms=search_ms),
    )
    t0 = time.perf_counter()
    first_text_ms: float | None = None
    finished = False
    try:
        with closing(generate_stream(question, context, llm)) as items:
            for item in items:
                if isinstance(item, Delta):
                    if first_text_ms is None:
                        first_text_ms = _ms(t0)
                    yield _sse("delta", StreamDelta(text=item.text))
                elif isinstance(item, Reset):
                    yield _sse("reset", StreamReset(reason=item.reason))
                else:
                    generation_ms = _ms(t0)
                    log.info("stream: primeiro texto em %s ms, geração em %s ms", first_text_ms, generation_ms)
                    finished = True
                    yield _sse("done", _response(question, context, item, llm.model, search_ms, generation_ms))
    except LLMError as e:
        finished = True
        yield _sse("error", StreamError(status=_status_for(e), detail=str(e)))
    except Exception:
        # O status 200 já foi enviado: o erro só pode chegar como evento.
        log.exception("stream: falha inesperada na geração")
        finished = True
        yield _sse("error", StreamError(status=500, detail="Erro interno durante a geração."))
    finally:
        if not finished:
            log.info("stream: interrompido pelo cliente após %s ms de geração", _ms(t0))


async def _in_threadpool(events: Generator[str, None, None]) -> AsyncGenerator[str, None]:
    try:
        async for event in iterate_in_threadpool(events):
            yield event
    finally:
        events.close()


class _SSEResponse(StreamingResponse):
    """Fecha o gerador ao terminar, inclusive quando o cliente desconecta.

    O Starlette não faz isso sozinho, e sem o fechamento o Ollama poderia seguir
    gerando uma resposta que ninguém vai ler. Se o cliente sair enquanto se
    espera um fragmento, o fechamento acontece quando ele chegar.
    """

    def __init__(self, events: Generator[str, None, None]) -> None:
        self._events = _in_threadpool(events)
        super().__init__(
            self._events,
            media_type="text/event-stream",
            # Sem cache e sem buffer em proxies, senão os eventos chegam juntos.
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        try:
            await super().__call__(scope, receive, send)
        finally:
            await self._events.aclose()


@router.post(
    "/query/stream",
    response_class=StreamingResponse,
    responses={
        200: {"content": {"text/event-stream": {}}, "description": "Eventos context, delta, reset, done e error"}
    },
)
async def query_stream(req: QueryRequest, request: Request) -> StreamingResponse:
    question, context, search_ms = await _retrieve(req, request)
    return _SSEResponse(_events(question, context, request.app.state.llm, search_ms))
