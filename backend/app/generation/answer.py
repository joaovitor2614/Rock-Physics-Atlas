"""Componente generativo do RAG: resposta fundamentada nos chunks recuperados.

Fluxo (chamado por POST /api/query e POST /api/query/stream):
1. `build_context` numera os chunks e respeita o orçamento de caracteres;
2. o LLM responde em JSON validado por schema (`GeneratedAnswer`): texto com
   marcadores [n], lista de citações e a flag `insufficient_context`;
3. o código valida as citações e confere os números da resposta contra os
   trechos citados (app.generation.verify).

`generate` devolve a resposta pronta. `generate_stream` entrega o texto à
medida que é gerado e termina com o mesmo resultado verificado.

A proveniência nunca vem do LLM: ele só devolve números de trecho, e o código
traduz [n] para chunk_id, documento e página.

O prompt está em inglês, como o da extração (modelos locais seguem instruções
em inglês com mais consistência); a resposta sai no idioma da pergunta.
"""
from __future__ import annotations

import json
from collections.abc import Generator
from contextlib import closing
from dataclasses import dataclass, field

from pydantic import ValidationError

from app.core.exceptions.llm.exceptions import LLMInvalidResponseError
from app.extraction.llm import LLMClient
from app.generation.context import Context
from app.generation.stream import AnswerDecoder
from app.generation.verify import resolve_citations, unverified_numbers
from app.retrieval.search import Hit
from app.schemas.generation import GeneratedAnswer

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


@dataclass
class Generation:
    answer: str
    insufficient_context: bool
    citations: list[tuple[int, Hit]]  # (n, chunk citado como [n])
    unverified_numbers: list[str]
    warnings: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Delta:
    """Pedaço novo do texto da resposta, ainda não verificado."""

    text: str


@dataclass(frozen=True)
class Reset:
    """O texto entregue até aqui deve ser descartado: vem uma nova tentativa."""

    reason: str


def user_prompt(query: str, context: Context) -> str:
    return f"Excerpts:\n\n{context.text}\n\nQuestion: {query}"


def _prompt(query: str, context: Context, last_error: Exception | None) -> str:
    prompt = user_prompt(query, context)
    if last_error is not None:
        prompt += (
            "\n\nYour previous answer was invalid for the JSON schema: "
            f"{last_error}. Answer again with valid JSON only."
        )
    return prompt


def _invalid(llm: LLMClient, last_error: Exception | None) -> LLMInvalidResponseError:
    return LLMInvalidResponseError(
        f"{llm.model} devolveu JSON inválido em {MAX_ATTEMPTS} tentativas: {last_error}"
    )


def _ask(query: str, context: Context, llm: LLMClient) -> GeneratedAnswer:
    """Chama o LLM e valida o JSON, com uma nova tentativa (como na extração)."""
    schema = GeneratedAnswer.model_json_schema()
    last_error: Exception | None = None
    for _ in range(MAX_ATTEMPTS):
        text = llm.complete_json(SYSTEM_PROMPT, _prompt(query, context, last_error), schema)
        try:
            return GeneratedAnswer.model_validate_json(text)
        except (ValidationError, json.JSONDecodeError) as e:
            last_error = e
    raise _invalid(llm, last_error)


def _nothing_retrieved() -> Generation:
    # Nada recuperado (ex.: filtros que excluem tudo): o LLM não é chamado.
    return Generation(
        answer="Nenhum trecho do corpus foi recuperado para esta pergunta.",
        insufficient_context=True,
        citations=[],
        unverified_numbers=[],
    )


def _check(query: str, context: Context, out: GeneratedAnswer) -> Generation:
    """Valida as citações e confere os números da resposta."""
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


def generate(query: str, context: Context, llm: LLMClient) -> Generation:
    if not context.hits:
        return _nothing_retrieved()
    return _check(query, context, _ask(query, context, llm))


def generate_stream(
    query: str, context: Context, llm: LLMClient
) -> Generator[Delta | Reset | Generation, None, None]:
    """Como `generate`, entregando `Delta`s; o último item é sempre a `Generation`.

    Levanta as mesmas exceções. Fechar o gerador encerra a chamada ao LLM.
    """
    if not context.hits:
        yield _nothing_retrieved()
        return

    schema = GeneratedAnswer.model_json_schema()
    last_error: Exception | None = None
    for _ in range(MAX_ATTEMPTS):
        if last_error is not None:
            yield Reset("O LLM devolveu uma resposta inválida; gerando novamente.")
        decoder = AnswerDecoder()
        parts: list[str] = []
        prompt = _prompt(query, context, last_error)
        with closing(llm.stream_json(SYSTEM_PROMPT, prompt, schema)) as fragments:
            for fragment in fragments:
                parts.append(fragment)
                if text := decoder.feed(fragment):
                    yield Delta(text)
        try:
            out = GeneratedAnswer.model_validate_json("".join(parts))
        except (ValidationError, json.JSONDecodeError) as e:
            last_error = e
            continue
        yield _check(query, context, out)
        return
    raise _invalid(llm, last_error)
