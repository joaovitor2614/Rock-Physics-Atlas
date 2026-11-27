"""Schema dos valores extraídos.

Dois níveis, para separar o que o LLM interpreta do que o código garante:

- `ExtractedValue` / `ChunkExtraction`: o que o LLM devolve para um chunk.
  Todos os campos são cópias do texto ("como está escrito"); o LLM não converte
  unidades nem informa página ou documento.
- `Record`: o registro final. O código anexa a proveniência (`Source`), o
  intervalo localizado no texto do chunk (`span`) e o número interpretado.
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

# Escopo do MVP (README): Vp, Vs, densidade e porosidade.
Property = Literal["vp", "vs", "rho", "phi"]
Origin = Literal["measured", "cited", "unknown"]
Status = Literal["located", "not_found", "ambiguous", "unparsable"]


class ExtractedValue(BaseModel):
    """Um valor de uma propriedade, copiado literalmente do chunk."""

    property: Property = Field(description="vp, vs, rho (densidade) ou phi (porosidade)")
    value_raw: str = Field(
        description='O número exatamente como aparece no texto, ex.: "2,43", "24.3", "0,30 – 0,45"'
    )
    unit_raw: str | None = Field(
        default=None, description='Unidade como aparece no texto ou no cabeçalho, ex.: "km/s", "%", "g/cm3"'
    )
    sample: str | None = Field(
        default=None, description="Rótulo da linha ou nome da amostra, como escrito"
    )
    lithology: str | None = Field(default=None, description="Litologia como escrita, ex.: \"Arenitos Limpos\"")
    conditions: str | None = Field(
        default=None, description="Pressão efetiva, fluido, saturação etc., como escritos; null se ausentes"
    )
    origin: Origin = Field(
        description="measured se o trabalho determinou o valor; cited se reproduz outro trabalho; unknown se não dá para saber"
    )
    cited_ref: str | None = Field(default=None, description='Referência citada, ex.: "Han et al. (1986)"')


class ChunkExtraction(BaseModel):
    values: list[ExtractedValue]


class Source(BaseModel):
    doc_id: str
    page: int
    chunk_id: str
    caption: str | None = None
    section: str | None = None


class Record(BaseModel):
    extracted: ExtractedValue
    source: Source
    # Número interpretado de value_raw, ainda na unidade original.
    # Um valor único tem value_min == value_max.
    value_min: float | None = None
    value_max: float | None = None
    span: tuple[int, int] | None = None  # posição de value_raw no texto do chunk
    status: Status
    model: str
