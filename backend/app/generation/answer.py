"""Componente generativo do RAG: resposta fundamentada nos chunks recuperados.

Fluxo (chamado por POST /api/query):
1. `build_context` numera os chunks e respeita o orçamento de caracteres;
2. o LLM responde em JSON validado por schema (`GeneratedAnswer`): texto com
   marcadores [n], lista de citações e a flag `insufficient_context`;
3. o código valida as citações e confere os números da resposta contra os
   trechos citados (app.generation.verify).

A proveniência nunca vem do LLM: ele só devolve números de trecho, e o código
traduz [n] para chunk_id, documento e página.

O prompt está em inglês, como o da extração (modelos locais seguem instruções
em inglês com mais consistência); a resposta sai no idioma da pergunta.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field

from pydantic import BaseModel, Field, ValidationError

from app.extraction.llm import LLMClient, LLMInvalidResponseError
from app.generation.context import Context
from app.generation.verify import resolve_citations, unverified_numbers
from app.retrieval.search import Hit

MAX_ATTEMPTS = 2

SYSTEM_PROMPT = """\
You answer questions about rock physics using only the numbered excerpts from \
scientific papers given by the user.

Rules:
1. Use only information stated in the excerpts. Do not use outside knowledge, \
even if you know the answer.
2. After every sentence that states a fact or a value, cite the excerpt(s) that \
support it with their numbers in square brackets, e.g. [2] or [1, 3].
3. Copy numbers and units exactly as written in the excerpt. Do not convert, \
round, average or compute new values.
4. Say whether a value was measured in the paper or cited from another work \
when the excerpt makes it clear.
5. If the excerpts do not answer the question, or answer only part of it, say \
so plainly and set insufficient_context to true. Never guess.
6. Answer in the same language as the question. Be concise.
7. citations lists every excerpt number cited in the answer.
"""


class GeneratedAnswer(BaseModel):
    """O que o LLM devolve (JSON restrito a este schema)."""

    answer: str = Field(description="Resposta com citações [n] após cada afirmação")
    citations: list[int] = Field(description="Números dos trechos citados na resposta")
    insufficient_context: bool = Field(
        description="true se os trechos não respondem a pergunta, ou só parte dela"
    )


@dataclass
class Generation:
    answer: str
    insufficient_context: bool
    citations: list[tuple[int, Hit]]  # (n, chunk citado como [n])
    unverified_numbers: list[str]
    warnings: list[str] = field(default_factory=list)


def user_prompt(query: str, context: Context) -> str:
    return f"Excerpts:\n\n{context.text}\n\nQuestion: {query}"


def _ask(query: str, context: Context, llm: LLMClient) -> GeneratedAnswer:
    """Chama o LLM e valida o JSON, com uma nova tentativa (como na extração)."""
    base = user_prompt(query, context)
    schema = GeneratedAnswer.model_json_schema()
    last_error: Exception | None = None
    for _ in range(MAX_ATTEMPTS):
        prompt = base
        if last_error is not None:
            prompt += (
                "\n\nYour previous answer was invalid for the JSON schema: "
                f"{last_error}. Answer again with valid JSON only."
            )
        text = llm.complete_json(SYSTEM_PROMPT, prompt, schema)
        try:
            return GeneratedAnswer.model_validate_json(text)
        except (ValidationError, json.JSONDecodeError) as e:
            last_error = e
    raise LLMInvalidResponseError(
        f"{llm.model} devolveu JSON inválido em {MAX_ATTEMPTS} tentativas: {last_error}"
    )


def generate(query: str, context: Context, llm: LLMClient) -> Generation:
    if not context.hits:
        # Nada recuperado (ex.: filtros que excluem tudo): não chama o LLM.
        return Generation(
            answer="Nenhum trecho do corpus foi recuperado para esta pergunta.",
            insufficient_context=True,
            citations=[],
            unverified_numbers=[],
        )

    out = _ask(query, context, llm)
    valid, warnings = resolve_citations(out.citations, out.answer, len(context.hits))
    cited = [(n, context.hits[n - 1]) for n in valid]
    unverified = unverified_numbers(out.answer, [h.text for _, h in cited], query)
    if unverified:
        warnings.append(
            "números sem correspondência literal nos trechos citados: " + ", ".join(unverified)
        )
    if context.dropped:
        warnings.append(f"{context.dropped} trecho(s) recuperado(s) ficaram fora do contexto por tamanho")
    return Generation(
        answer=out.answer,
        insufficient_context=out.insufficient_context,
        citations=cited,
        unverified_numbers=unverified,
        warnings=warnings,
    )
