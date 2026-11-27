import json

import pytest
from langchain_core.documents import Document

from app.extraction.extract import ask_llm, extract_chunk
from app.extraction.locate import locate, parse_value

# Trecho real de data/parsed/371-DISSERT-Mario-Florencio-2021.jsonl (Tabela 1).
TABLE = (
    "Tabela 1: Propriedades da matriz sólida\n"
    "|Col1|GrupoPetrofísico|Col3|V nCl|ρm(g/cm3)|\n"
    "|---|---|---|---|---|\n"
    "||**Arenitos Limpos**||<0,02|2,65|\n"
    "||**Wackes**||0,12 – 0,30|2,67|\n"
    "||**Folhelhos com**|0,30 – 0,45|0,30 – 0,45|2,73|\n"
    "||**Folhelhos Puro**||1,00|2,73|"
)


# --- locate ---------------------------------------------------------------

def test_locate_single_occurrence():
    loc = locate("2,67", TABLE)
    assert loc.status == "located"
    assert TABLE[slice(*loc.span)] == "2,67"


def test_locate_accepts_other_decimal_separator():
    assert locate("2.67", TABLE).status == "located"


def test_locate_rejects_invented_or_changed_digits():
    assert locate("2,76", TABLE).status == "not_found"
    assert locate("2,6", TABLE).status == "not_found"  # não casa dentro de "2,65"


def test_locate_does_not_match_inside_larger_number():
    assert locate("2,4", "Vp = 12,45 km/s").status == "not_found"
    assert locate("2,4", "Vp = 2,45 km/s").status == "not_found"


def test_locate_range_with_different_dash():
    assert locate("0,12-0,30", TABLE).status == "located"


def test_locate_uses_sample_to_disambiguate():
    assert locate("2,73", TABLE).status == "ambiguous"
    loc = locate("2,73", TABLE, sample="Folhelhos Puro")
    assert loc.status == "located"
    line = TABLE[TABLE.rfind("\n", 0, loc.span[0]) + 1 :]
    assert line.startswith("||**Folhelhos Puro**")


def test_locate_without_number():
    assert locate("n/a", TABLE).status == "not_found"


# --- parse_value ----------------------------------------------------------

@pytest.mark.parametrize(
    ("raw", "unit", "expected"),
    [
        ("2,43", None, (2.43, 2.43)),
        ("2.43", "km/s", (2.43, 2.43)),
        ("0,30 – 0,45", None, (0.30, 0.45)),
        ("0.12-0.30", None, (0.12, 0.30)),
        ("−0,05", None, (-0.05, -0.05)),
        ("0,045", None, (0.045, 0.045)),
        ("3,450", "m/s", (3450.0, 3450.0)),
        ("3,450", "km/s", (3.45, 3.45)),
        ("3.450,5", "m/s", (3450.5, 3450.5)),
        ("<0,02", None, (0.02, 0.02)),
    ],
)
def test_parse_value(raw, unit, expected):
    assert parse_value(raw, unit) == pytest.approx(expected)


def test_parse_value_rejects_non_numbers():
    assert parse_value("n/a") is None
    assert parse_value("1, 2 e 3") is None


# --- extract com LLM falso --------------------------------------------------

class FakeLLM:
    model = "fake"

    def __init__(self, *answers: str) -> None:
        self.answers = list(answers)
        self.prompts: list[str] = []

    def complete_json(self, system, user, schema):
        self.prompts.append(user)
        return self.answers.pop(0)


def _chunk() -> Document:
    return Document(
        page_content=TABLE,
        metadata={
            "doc_id": "371-DISSERT-Mario-Florencio-2021",
            "page": 45,
            "chunk_id": "371-DISSERT-Mario-Florencio-2021:t1",
            "caption": "Tabela 1: Propriedades da matriz sólida",
            "section": "3.2 Construção de um Modelo Petrofísico",
            "type": "table",
        },
    )


def _answer(*values: dict) -> str:
    return json.dumps({"values": list(values)})


def test_extract_attaches_provenance_and_status():
    llm = FakeLLM(
        _answer(
            {"property": "rho", "value_raw": "2,67", "unit_raw": "g/cm3", "sample": "Wackes", "origin": "unknown"},
            {"property": "rho", "value_raw": "2,99", "unit_raw": "g/cm3", "sample": "Wackes", "origin": "unknown"},
        )
    )
    ok, invented = extract_chunk(_chunk(), llm)

    assert ok.status == "located"
    assert ok.value_min == ok.value_max == pytest.approx(2.67)
    assert ok.source.chunk_id == "371-DISSERT-Mario-Florencio-2021:t1"
    assert ok.source.page == 45
    assert ok.model == "fake"

    assert invented.status == "not_found"
    assert invented.span is None


def test_extract_retries_once_on_invalid_json():
    llm = FakeLLM("{not json", _answer())
    assert ask_llm(_chunk(), llm) == []
    assert "previous answer was invalid" in llm.prompts[1]


def test_extract_gives_up_after_two_invalid_answers():
    llm = FakeLLM('{"values": [{"property": "k"}]}', "{}")
    with pytest.raises(ValueError, match="resposta inválida"):
        ask_llm(_chunk(), llm)
