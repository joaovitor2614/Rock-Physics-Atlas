"""Monta o contexto enviado ao LLM a partir dos chunks recuperados.

Cada chunk entra numerado ([1], [2], ...) com documento, página, seção e
legenda, para que o LLM possa citar por número e a API traduza o número de
volta em chunk_id. Os chunks entram inteiros e em ordem de rank até o
orçamento de caracteres: cortar uma tabela no meio separaria valores do
cabeçalho que diz o que eles são.
"""
from __future__ import annotations

import os
from collections.abc import Sequence
from dataclasses import dataclass

from app.retrieval.search import Hit

# ~16 mil caracteres ≈ 5-6 mil tokens: cabe no num_ctx padrão do Ollama
# (16384, ver app.extraction.llm) com folga para o prompt e a resposta.
DEFAULT_CONTEXT_CHARS = 16_000


def context_budget() -> int:
    return int(os.environ.get("RPA_QUERY_CONTEXT_CHARS") or DEFAULT_CONTEXT_CHARS)


@dataclass(frozen=True)
class Context:
    hits: list[Hit]  # chunks que entraram; hits[n - 1] é o chunk [n]
    text: str
    dropped: int  # chunks recuperados que não couberam no orçamento


def _render(n: int, hit: Hit) -> str:
    m = hit.metadata
    head = [f"[{n}] document: {m.get('source_file') or m['doc_id']}"]
    if m.get("page") is not None:
        head.append(f"page {m['page']}")
    if m.get("section"):
        head.append(f"section: {m['section']}")
    if m.get("caption"):
        head.append(f"caption: {m['caption']}")
    return " | ".join(head) + "\n" + hit.text.strip()


def build_context(hits: Sequence[Hit], budget: int | None = None) -> Context:
    """Inclui os chunks em ordem de rank enquanto couberem no orçamento.

    O primeiro chunk sempre entra, mesmo maior que o orçamento: sem ele não há
    resposta possível. Depois do primeiro que não cabe, nenhum outro entra, para
    que o contexto seja sempre um prefixo do ranking.
    """
    budget = context_budget() if budget is None else budget
    used: list[Hit] = []
    blocks: list[str] = []
    size = 0
    for hit in hits:
        block = _render(len(used) + 1, hit)
        if used and size + len(block) > budget:
            break
        used.append(hit)
        blocks.append(block)
        size += len(block) + 2
    return Context(hits=used, text="\n\n".join(blocks), dropped=len(hits) - len(used))
