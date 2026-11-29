"""Citações e números da resposta conferidos contra o contexto.

Mesma defesa da extração (ver app.extraction.locate): o LLM pode citar um
chunk que não existe ou escrever um número que não está na fonte. Aqui:
- citações fora de [1..n] são descartadas e viram aviso;
- cada número da resposta é procurado literalmente nos chunks citados. O que
  não for encontrado vai para `unverified_numbers`; a resposta não é alterada
  e quem consome a API decide como sinalizar.
"""
from __future__ import annotations

import re
from collections.abc import Iterable, Sequence

from app.extraction.locate import locate

_CITATION = re.compile(r"\[(\d+(?:\s*,\s*\d+)*)\]")
# Número que não faz parte de um identificador ("bge-m3", "g/cm3", "RO330B").
_NUMBER = re.compile(r"(?<![\w.,])[-−]?\d+(?:[.,]\d+)*(?![\w])")


def cited_numbers(answer: str) -> list[int]:
    """Números [n] e [n, m] citados no texto, na ordem em que aparecem."""
    out: list[int] = []
    for m in _CITATION.finditer(answer):
        out.extend(int(x) for x in m.group(1).split(","))
    return out


def resolve_citations(declared: Iterable[int], answer: str, n_chunks: int) -> tuple[list[int], list[str]]:
    """Une as citações declaradas no JSON com as [n] do texto e valida.

    Devolve as válidas (sem repetição, em ordem crescente) e os avisos.
    """
    wanted = set(declared) | set(cited_numbers(answer))
    valid = sorted(n for n in wanted if 1 <= n <= n_chunks)
    warnings = [
        f"citação [{n}] ignorada: o contexto tem só {n_chunks} trecho(s)"
        for n in sorted(wanted - set(valid))
    ]
    return valid, warnings


def numbers_in(text: str) -> list[str]:
    """Números do texto, sem os marcadores de citação, sem repetição."""
    seen: dict[str, None] = {}
    for m in _NUMBER.finditer(_CITATION.sub(" ", text)):
        seen.setdefault(m.group(0).replace("−", "-"), None)
    return list(seen)


def unverified_numbers(answer: str, cited_texts: Sequence[str], query: str = "") -> list[str]:
    """Números da resposta que não aparecem em nenhum dos trechos citados.

    Números que já estavam na pergunta não são conferidos: repeti-los não é
    afirmar nada sobre a fonte.
    """
    from_query = set(numbers_in(query))
    return [
        n
        for n in numbers_in(answer)
        if n not in from_query and not any(locate(n, t).status != "not_found" for t in cited_texts)
    ]
