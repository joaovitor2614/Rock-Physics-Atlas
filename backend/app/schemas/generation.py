"""Schema da saída do LLM na geração de respostas (ver app.generation.answer).

É o JSON Schema enviado ao Ollama em `format`: o LLM só pode responder nesse
formato. O contrato da API (POST /api/query) está em app.schemas.query.
"""
from __future__ import annotations

from pydantic import BaseModel, Field


class GeneratedAnswer(BaseModel):
    """O que o LLM devolve (JSON restrito a este schema)."""

    answer: str = Field(description="Resposta com citações [n] após cada afirmação")
    citations: list[int] = Field(description="Números dos trechos citados na resposta")
    insufficient_context: bool = Field(
        description="true se os trechos não respondem a pergunta, ou só parte dela"
    )
