"""Extração estruturada de valores de um chunk com LLM.

Divisão de responsabilidades:
- O LLM só interpreta: qual célula é Vp, de qual amostra e litologia, em quais
  condições, se o valor é medido ou citado. Ele copia os números como estão.
- O código garante: proveniência (documento, página, chunk_id vêm do chunk,
  nunca do LLM), presença literal do número no texto (`locate`) e conversão
  do texto em número (`parse_value`).

O prompt está em inglês porque modelos locais seguem instruções em inglês com
mais consistência, e o corpus mistura artigos em inglês e português.
"""
from __future__ import annotations

import json
from typing import Any

from langchain_core.documents import Document
from pydantic import ValidationError

from app.extraction.llm import LLMClient
from app.extraction.locate import locate, parse_value
from app.schemas.record import ChunkExtraction, ExtractedValue, Record, Source

MAX_ATTEMPTS = 2

SYSTEM_PROMPT = """\
You extract rock-physics measurements from one excerpt of a scientific paper.

Extract only these properties:
- vp: P-wave velocity
- vs: S-wave velocity
- rho: density (bulk, grain or matrix density)
- phi: porosity

Rules:
1. Copy every number exactly as written in the excerpt, character by character,
   including the decimal separator ("2,43" stays "2,43"). Never convert units,
   round, compute or infer values. A range such as "0,30 – 0,45" is one value.
2. unit_raw is the unit as written next to the value or in the column header.
3. sample is the row label or sample name as written; lithology is the rock
   type as written, in the original language.
4. origin is "cited" when the excerpt attributes the value to another work
   (a reference, "after X", "from X", a footnote such as "*"); "measured" when
   it is the paper's own result; otherwise "unknown".
5. Do not extract moduli, Vp/Vs ratios, impedances or any other property.
   Skip cells that are empty or not numeric.
6. If the excerpt contains none of these properties, return {"values": []}.
"""


def _user_prompt(chunk: Document) -> str:
    meta = chunk.metadata
    parts = []
    if meta.get("section"):
        parts.append(f"Section: {meta['section']}")
    if meta.get("caption"):
        parts.append(f"Table caption: {meta['caption']}")
    parts.append("Excerpt:\n" + chunk.page_content)
    return "\n".join(parts)


def _schema() -> dict[str, Any]:
    return ChunkExtraction.model_json_schema()


def ask_llm(chunk: Document, client: LLMClient) -> list[ExtractedValue]:
    """Pede a extração ao LLM e valida com o schema, com uma nova tentativa."""
    user = _user_prompt(chunk)
    last_error: Exception | None = None
    for _ in range(MAX_ATTEMPTS):
        prompt = user
        if last_error is not None:
            prompt += (
                "\n\nYour previous answer was invalid for the JSON schema: "
                f"{last_error}. Answer again with valid JSON only."
            )
        text = client.complete_json(SYSTEM_PROMPT, prompt, _schema())
        try:
            return ChunkExtraction.model_validate_json(text).values
        except (ValidationError, json.JSONDecodeError) as e:
            last_error = e
    raise ValueError(f"{chunk.metadata.get('chunk_id')}: resposta inválida após {MAX_ATTEMPTS} tentativas: {last_error}")


def to_records(chunk: Document, values: list[ExtractedValue], model: str) -> list[Record]:
    meta = chunk.metadata
    source = Source(
        doc_id=meta["doc_id"],
        page=meta["page"],
        chunk_id=meta["chunk_id"],
        caption=meta.get("caption"),
        section=meta.get("section"),
    )
    records = []
    for v in values:
        loc = locate(v.value_raw, chunk.page_content, v.sample)
        parsed = parse_value(v.value_raw, v.unit_raw)
        if loc.status == "not_found":
            status = "not_found"
        elif parsed is None:
            status = "unparsable"
        else:
            status = loc.status
        records.append(
            Record(
                extracted=v,
                source=source,
                value_min=parsed[0] if parsed else None,
                value_max=parsed[1] if parsed else None,
                span=loc.span,
                status=status,
                model=model,
            )
        )
    return records


def extract_chunk(chunk: Document, client: LLMClient) -> list[Record]:
    return to_records(chunk, ask_llm(chunk, client), client.model)
