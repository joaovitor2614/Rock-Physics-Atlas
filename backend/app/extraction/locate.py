"""Confere que um número devolvido pelo LLM existe literalmente no chunk.

É a defesa barata contra números inventados: o LLM copia o número do texto,
e aqui o código procura essa cópia.

Tolerâncias (só de forma, nunca de dígitos):
- vírgula ou ponto como separador decimal ("2,43" casa com "2.43");
- espaços e traços variados em intervalos ("0,30 – 0,45" casa com "0.30-0.45");
- sinal de menos tipográfico ("−0,05" casa com "-0,05").
Dígitos diferentes nunca casam, e "2,4" não casa dentro de "12,45".
"""
from __future__ import annotations

import re
from dataclasses import dataclass

_NUMBER = re.compile(r"[-−]?\d+(?:[.,]\d+)*(?:[eE][-+]?\d+)?")
_DASHES = "-–—"


@dataclass(frozen=True)
class Location:
    span: tuple[int, int] | None
    status: str  # "located" | "not_found" | "ambiguous"


def _pattern(value_raw: str) -> re.Pattern[str] | None:
    raw = value_raw.strip()
    if not _NUMBER.search(raw):
        return None
    out: list[str] = []
    for ch in raw:
        if ch.isdigit():
            out.append(ch)
        elif ch in ".,":
            out.append("[.,]")
        elif ch in _DASHES + "−":
            # Entre dígitos é separador de intervalo: aceita espaços em volta.
            sep = r"\s*" if out and out[-1][-1:].isdigit() else ""
            out.append(f"{sep}[{_DASHES}−]{sep}")
        elif ch.isspace():
            out.append(r"\s*")
        else:
            out.append(re.escape(ch))
    body = "".join(out)
    body = re.sub(r"(\\s\*)+", r"\\s*", body)
    # Não pode estar colado a outro dígito ou a um separador decimal seguido de dígito.
    return re.compile(rf"(?<![\d.,]){body}(?!\d|[.,]\d)")


def _clean(text: str) -> str:
    return re.sub(r"[*_]", "", text).casefold()


def locate(value_raw: str, chunk_text: str, sample: str | None = None) -> Location:
    """Procura `value_raw` em `chunk_text`.

    Com várias ocorrências, usa `sample` (rótulo da linha) para escolher a da
    linha certa. Se mesmo assim não der para decidir, devolve "ambiguous" com
    a primeira ocorrência, para a revisão humana conferir.
    """
    pat = _pattern(value_raw)
    if pat is None:
        return Location(None, "not_found")
    matches = list(pat.finditer(chunk_text))
    if not matches:
        return Location(None, "not_found")
    if len(matches) == 1:
        return Location(matches[0].span(), "located")

    if sample and _clean(sample).strip():
        key = _clean(sample).strip()
        for m in matches:
            line_start = chunk_text.rfind("\n", 0, m.start()) + 1
            line_end = chunk_text.find("\n", m.end())
            line = chunk_text[line_start : line_end if line_end != -1 else None]
            if key in _clean(line):
                return Location(m.span(), "located")
    return Location(matches[0].span(), "ambiguous")
