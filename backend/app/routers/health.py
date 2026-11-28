"""GET /api/health: estado do serviço (chunks carregados e LLM configurado)."""
from __future__ import annotations

from fastapi import APIRouter, Request

from app.schemas.search import HealthResponse

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health(request: Request) -> HealthResponse:
    state = request.app.state
    return HealthResponse(
        status="ok",
        chunks=len(state.chunks),
        documents=state.chunks.doc_ids,
        llm_provider=state.llm.provider,
        llm_model=state.llm.model,
    )
