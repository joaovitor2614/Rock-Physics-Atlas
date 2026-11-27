"""Confere que um valor devolvido pelo LLM existe literalmente no chunk.

É a defesa barata contra números inventados: o LLM copia `value_raw` do texto,
e aqui o código procura essa cópia. A conversão de unidade acontece depois,
sobre o número já localizado, nunca antes da checagem.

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
# Unidades em que "3,450" quase sempre é milhar (3450 m/s), e não 3,45.
_LARGE_UNITS = re.compile(r"^\s*(m/s|m\s*s-1|m\.s-1|ft/s|kg/m3|kg/m³|kg\s*m-3)\s*$", re.IGNORECASE)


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


def _to_float(token: str, unit_raw: str | None) -> float:
    t = token.replace("−", "-")
    if "," in t and "." in t:
        # O último separador é o decimal: "3.450,5" ou "3,450.5".
        if t.rfind(",") > t.rfind("."):
            t = t.replace(".", "").replace(",", ".")
        else:
            t = t.replace(",", "")
    elif "," in t:
        integer, _, frac = t.rpartition(",")
        is_thousands = (
            len(frac) == 3
            and integer.lstrip("-") not in ("", "0")
            and unit_raw is not None
            and bool(_LARGE_UNITS.match(unit_raw))
        )
        t = t.replace(",", "") if is_thousands else integer.replace(",", "") + "." + frac
    return float(t)


def parse_value(value_raw: str, unit_raw: str | None = None) -> tuple[float, float] | None:
    """Converte "2,43" em (2.43, 2.43) e "0,30 – 0,45" em (0.30, 0.45).

    Devolve None se não houver número, ou se houver mais de dois.
    """
    raw = value_raw.strip()
    # Um traço entre dois números é separador de intervalo, não sinal de menos.
    raw = re.sub(rf"(?<=\d)\s*[{_DASHES}]\s*(?=\d)", " | ", raw)
    tokens = _NUMBER.findall(raw)
    if not tokens or len(tokens) > 2:
        return None
    nums = [_to_float(t, unit_raw) for t in tokens]
    return (min(nums), max(nums))
