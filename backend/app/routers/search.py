"""POST /api/search: devolve os chunks recuperados para um prompt."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request
from fastapi.concurrency import run_in_threadpool

from app.retrieval.search import Hit, search
from app.schemas.search import ChunkHit, SearchRequest, SearchResponse

router = APIRouter(prefix="/api", tags=["search"])


def to_chunk_hit(rank: int, h: Hit) -> ChunkHit:
    m = h.metadata
    return ChunkHit(
        rank=rank,
        chunk_id=h.chunk_id,
        doc_id=m["doc_id"],
        source_file=m.get("source_file"),
        page=m.get("page"),
        type=m.get("type"),
        section=m.get("section"),
        caption=m.get("caption"),
        text=h.text,
        score=h.score,
        dense_score=h.dense_score,
        sparse_score=h.sparse_score,
        dense_rank=h.dense_rank,
        sparse_rank=h.sparse_rank,
    )


@router.post("/search", response_model=SearchResponse)
async def search_chunks(req: SearchRequest, request: Request) -> SearchResponse:
    chunks = request.app.state.chunks
    query = req.query.strip()
    if not query:
        raise HTTPException(422, "query vazia")
    # O encode do bge-m3 é síncrono e pesado: fora do event loop.
    hits = await run_in_threadpool(
        search,
        chunks,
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
        total_chunks=len(chunks),
        hits=[to_chunk_hit(r, h) for r, h in enumerate(hits, start=1)],
    )
