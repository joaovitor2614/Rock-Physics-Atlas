"""POST /api/query e o componente generativo (contexto, citações, números).

Sem rede: o encoder e o LLM são falsos, como em test_api.py.
"""
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.chunk import ChunkManager
from app.extraction.llm import LLMConnectionError, LLMTimeoutError
from app.generation.context import build_context
from app.generation.verify import numbers_in, resolve_citations, unverified_numbers
from app.main import create_app
from app.retrieval.search import Hit
from test_api import FakeEncoder, data_root  # noqa: F401  (fixture)


class ScriptedLLM:
    """Devolve as respostas na ordem; uma exceção na lista é levantada."""

    provider = "fake"
    model = "fake-1"

    def __init__(self, *answers) -> None:
        self.answers = list(answers)
        self.calls: list[tuple[str, str]] = []

    def complete_json(self, system: str, user: str, schema: dict) -> str:
        self.calls.append((system, user))
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer


def _answer(text: str, citations: list[int], insufficient: bool = False) -> str:
    return json.dumps({"answer": text, "citations": citations, "insufficient_context": insufficient})


def _client(data_root: Path, llm: ScriptedLLM) -> TestClient:
    return TestClient(create_app(chunks=ChunkManager.load(data_root), encoder=FakeEncoder(), llm=llm))


def _hit(cid: str, text: str, **meta) -> Hit:
    metadata = {"doc_id": cid.split(":")[0], "chunk_id": cid, "page": 3, **meta}
    return Hit(cid, text, metadata, 1.0, 1.0, 0.0, 1, None)


# --- endpoint ----------------------------------------------------------------

def test_query_answers_with_citations_mapped_to_chunks(data_root: Path):
    llm = ScriptedLLM(_answer("Gassmann is used for fluid substitution [1].", [1]))
    with _client(data_root, llm) as c:
        body = c.post("/api/query", json={"query": "gassmann", "k": 2}).json()
        search_hits = c.post("/api/search", json={"query": "gassmann", "k": 2}).json()["hits"]

    assert body["answer"] == "Gassmann is used for fluid substitution [1]."
    assert body["insufficient_context"] is False
    assert body["citations"] == [{
        "n": 1, "chunk_id": "docA:p0", "doc_id": "docA", "source_file": "docA.pdf",
        "page": 1, "section": "Results", "caption": None,
    }]
    assert body["hits"] == search_hits
    assert (body["provider"], body["model"]) == ("fake", "fake-1")
    assert body["unverified_numbers"] == [] and body["warnings"] == []
    assert set(body["timings"]) == {"search_ms", "generation_ms"}

    # O LLM recebe os trechos numerados e a pergunta.
    _, user = llm.calls[0]
    assert "[1] document: docA.pdf | page 1 | section: Results\ngassmann fluid substitution" in user
    assert user.endswith("Question: gassmann")


def test_query_without_hits_does_not_call_llm(data_root: Path):
    llm = ScriptedLLM()
    with _client(data_root, llm) as c:
        body = c.post("/api/query", json={"query": "gassmann", "doc_ids": ["string"]}).json()
    assert body["hits"] == [] and body["citations"] == []
    assert body["insufficient_context"] is True
    assert llm.calls == []


def test_query_drops_citations_outside_context(data_root: Path):
    llm = ScriptedLLM(_answer("Porosity varies [1][9].", [1, 7]))
    with _client(data_root, llm) as c:
        body = c.post("/api/query", json={"query": "porosity", "k": 2}).json()
    assert [x["n"] for x in body["citations"]] == [1]
    assert any("[7]" in w for w in body["warnings"])
    assert any("[9]" in w for w in body["warnings"])


def test_query_flags_numbers_not_in_cited_chunks(data_root: Path):
    llm = ScriptedLLM(_answer("Velocity is 3,45 km/s [2].", [2]))
    with _client(data_root, llm) as c:
        body = c.post("/api/query", json={"query": "porosity velocity", "k": 2}).json()
    assert body["unverified_numbers"] == ["3,45"]
    assert body["answer"] == "Velocity is 3,45 km/s [2]."  # a resposta não é alterada


def test_query_retries_invalid_json_then_succeeds(data_root: Path):
    llm = ScriptedLLM("{not json", _answer("ok [1]", [1]))
    with _client(data_root, llm) as c:
        assert c.post("/api/query", json={"query": "gassmann"}).status_code == 200
    assert "previous answer was invalid" in llm.calls[1][1]


@pytest.mark.parametrize(
    ("answers", "status"),
    [
        ((LLMConnectionError("Ollama fora do ar"),), 503),
        ((LLMTimeoutError("sem resposta em 600s"),), 504),
        (("{}", '{"answer": 1}'), 502),
    ],
)
def test_query_maps_llm_errors_to_http(data_root: Path, answers, status):
    with _client(data_root, ScriptedLLM(*answers)) as c:
        r = c.post("/api/query", json={"query": "gassmann"})
    assert r.status_code == status
    assert r.json()["detail"]


def test_query_validates_request(data_root: Path):
    with _client(data_root, ScriptedLLM()) as c:
        assert c.post("/api/query", json={"query": "   "}).status_code == 422
        assert c.post("/api/query", json={"query": "x", "k": 13}).status_code == 422


# --- contexto ----------------------------------------------------------------

def test_context_keeps_whole_chunks_in_rank_order_within_budget():
    hits = [_hit(f"d:t{i}", "x" * 100, caption=f"Table {i}") for i in range(1, 5)]
    ctx = build_context(hits, budget=300)
    assert [h.chunk_id for h in ctx.hits] == ["d:t1", "d:t2"]
    assert ctx.dropped == 2
    assert ctx.text.startswith("[1] document: d | page 3 | caption: Table 1\n" + "x" * 100)
    assert "[2] document: d" in ctx.text and "[3]" not in ctx.text


def test_context_always_includes_first_chunk():
    ctx = build_context([_hit("d:t1", "x" * 500)], budget=100)
    assert len(ctx.hits) == 1 and ctx.dropped == 0


# --- citações e números ------------------------------------------------------

def test_resolve_citations_merges_json_and_text_markers():
    valid, warnings = resolve_citations([2], "A [1, 3]. B [5].", n_chunks=3)
    assert valid == [1, 2, 3]
    assert warnings == ["citação [5] ignorada: o contexto tem só 3 trecho(s)"]


def test_numbers_ignore_citations_and_identifiers():
    text = "Vp = 3,45 km/s [2] em g/cm3 no poço RO330B, φ entre 0,30–0,45 com bge-m3 [1, 2]."
    assert numbers_in(text) == ["3,45", "0,30", "0,45"]


def test_unverified_numbers_accepts_other_decimal_separator_and_query_numbers():
    chunk = "| Ro-20 | 2.65 | 25.7 |"
    assert unverified_numbers("ρ = 2,65 g/cm3 e φ = 25,7 % [1]", [chunk]) == []
    assert unverified_numbers("ρ = 2,56 g/cm3 [1]", [chunk]) == ["2,56"]
    assert unverified_numbers("Para 30 %, nada consta [1]", [chunk], query="porosidade 30 %") == []
    assert unverified_numbers("ρ = 2,65 [1]", []) == ["2,65"]  # sem citação, nada verificado
