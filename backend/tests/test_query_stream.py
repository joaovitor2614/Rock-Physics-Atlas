"""POST /api/query/stream, o decodificador incremental e o cancelamento.

Sem rede: o encoder e o LLM são falsos, como em test_query.py.
"""
import asyncio
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.chunk import ChunkManager
from app.core.exceptions.llm.exceptions import LLMConnectionError, LLMTimeoutError
from app.generation.context import build_context
from app.generation.stream import AnswerDecoder
from app.main import create_app
from app.retrieval.search import Hit
from app.routers.query import _events, _SSEResponse
from test_api import FakeEncoder, data_root  # noqa: F401  (fixture)


class StreamingLLM:
    """Cada resposta do roteiro sai em pedaços; uma exceção (sozinha ou entre eles) é levantada."""

    model = "fake-1"

    def __init__(self, *answers, size: int = 5) -> None:
        self.answers = list(answers)
        self.size = size
        self.prompts: list[str] = []
        self.closed = 0

    def complete_json(self, system: str, user: str, schema: dict) -> str:
        self.prompts.append(user)
        return self.answers.pop(0)

    def stream_json(self, system: str, user: str, schema: dict):
        self.prompts.append(user)
        answer = self.answers.pop(0)
        try:
            for part in answer if isinstance(answer, list) else [answer]:
                if isinstance(part, Exception):
                    raise part
                for i in range(0, len(part), self.size):
                    yield part[i : i + self.size]
        finally:
            self.closed += 1


def _answer(text: str, citations: list[int]) -> str:
    return json.dumps({"answer": text, "citations": citations, "insufficient_context": False})


def _client(data_root: Path, llm: StreamingLLM) -> TestClient:
    return TestClient(create_app(chunks=ChunkManager.load(data_root), encoder=FakeEncoder(), llm=llm))


def _parse(body: str) -> list[tuple[str, dict]]:
    out = []
    for block in body.split("\n\n"):
        if block:
            event, data = block.split("\n")
            out.append((event.removeprefix("event: "), json.loads(data.removeprefix("data: "))))
    return out


def _stream(client: TestClient, **body) -> list[tuple[str, dict]]:
    r = client.post("/api/query/stream", json={"query": "gassmann", "k": 2, **body})
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/event-stream")
    return _parse(r.text)


def _text(events: list[tuple[str, dict]]) -> str:
    return "".join(d["text"] for e, d in events if e == "delta")


# --- endpoint ----------------------------------------------------------------

def test_stream_sends_context_deltas_and_done(data_root: Path):
    text = 'Gassmann "fluid"\nsubstitution [1].'
    with _client(data_root, StreamingLLM(_answer(text, [1]))) as c:
        events = _stream(c)

    names = [e for e, _ in events]
    assert names[0] == "context" and names[-1] == "done"
    assert set(names[1:-1]) == {"delta"} and len(names) > 3
    assert _text(events) == text == events[-1][1]["answer"]
    assert events[0][1]["hits"] == events[-1][1]["hits"]
    assert events[0][1]["model"] == "fake-1"


def test_stream_done_matches_query_response(data_root: Path):
    answer = _answer("Velocity is 3,45 km/s [2][9].", [2])
    with _client(data_root, StreamingLLM(answer, answer)) as c:
        plain = c.post("/api/query", json={"query": "porosity velocity", "k": 2}).json()
        done = _stream(c, query="porosity velocity")[-1][1]
    assert plain.pop("timings").keys() == done.pop("timings").keys()
    assert done == plain
    assert done["unverified_numbers"] == ["3,45"] and done["warnings"]


def test_stream_without_hits_does_not_call_llm(data_root: Path):
    llm = StreamingLLM()
    with _client(data_root, llm) as c:
        events = _stream(c, doc_ids=["string"])
    assert [e for e, _ in events] == ["context", "done"]
    assert events[0][1]["hits"] == [] and events[1][1]["insufficient_context"] is True
    assert llm.prompts == []


def test_stream_validates_request(data_root: Path):
    with _client(data_root, StreamingLLM()) as c:
        assert c.post("/api/query/stream", json={"query": "   "}).status_code == 422
        assert c.post("/api/query/stream", json={"query": "x", "k": 13}).status_code == 422


@pytest.mark.parametrize(
    ("script", "status", "partial"),
    [
        (LLMConnectionError("Ollama fora do ar"), 503, ""),
        (LLMTimeoutError("sem resposta"), 504, ""),
        (['{"answer": "meio', LLMConnectionError("caiu")], 503, "meio"),
        (RuntimeError("bug"), 500, ""),
    ],
)
def test_stream_reports_failures_as_error_event(data_root: Path, script, status, partial):
    with _client(data_root, StreamingLLM(script)) as c:
        events = _stream(c)
    assert events[0][0] == "context" and events[-1][0] == "error"
    assert events[-1][1]["status"] == status and events[-1][1]["detail"]
    assert _text(events) == partial


def test_stream_resets_and_retries_invalid_json(data_root: Path):
    llm = StreamingLLM('{"answer": "ruim"}', _answer("boa [1]", [1]))
    with _client(data_root, llm) as c:
        events = _stream(c)
    names = [e for e, _ in events]
    cut = names.index("reset")
    assert _text(events[:cut]) == "ruim" and _text(events[cut:]) == "boa [1]"
    assert names[-1] == "done"
    assert "previous answer was invalid" in llm.prompts[1]


def test_stream_gives_up_after_two_invalid_answers(data_root: Path):
    with _client(data_root, StreamingLLM("{}", "{not json")) as c:
        events = _stream(c)
    assert [e for e, _ in events] == ["context", "reset", "error"]
    assert events[-1][1]["status"] == 502


# --- cancelamento ------------------------------------------------------------

@pytest.mark.parametrize("spec_version", ["2.3", "2.4"])
def test_client_disconnect_closes_llm_stream(spec_version: str):
    """ASGI 2.3: o servidor avisa por `receive`; 2.4: o `send` passa a falhar."""
    llm = StreamingLLM(_answer("x" * 400, []), size=2)
    hit = Hit("d:p1", "texto", {"doc_id": "d", "chunk_id": "d:p1"}, 1.0, 1.0, 0.0, 1, None)
    response = _SSEResponse(_events("pergunta", build_context([hit]), llm, 1.0))

    async def run() -> None:
        gone = asyncio.Event()
        deltas = 0

        async def receive():
            await gone.wait()
            return {"type": "http.disconnect"}

        async def send(message):
            nonlocal deltas
            if b"event: delta" in message.get("body", b""):
                deltas += 1
            if deltas >= 3:
                gone.set()
                if spec_version == "2.4":
                    raise OSError("cliente desconectou")
                await asyncio.sleep(0)

        try:
            await response({"type": "http", "asgi": {"spec_version": spec_version}}, receive, send)
        except Exception as e:  # no 2.4 o Starlette levanta ClientDisconnect
            assert type(e).__name__ == "ClientDisconnect"
        assert deltas < 100  # parou no meio, não consumiu a resposta inteira
        # Conferido ainda dentro do loop: não depende do coletor de lixo.
        assert llm.closed == 1

    asyncio.run(run())


# --- decodificador -----------------------------------------------------------

ANSWER = 'Vp = 3,45 km/s [1]\n"alta" \\ φ ≈ 25 % \t fim 🪨 {x}'


@pytest.mark.parametrize("ensure_ascii", [True, False])
def test_decoder_handles_any_split(ensure_ascii: bool):
    raw = json.dumps({"answer": ANSWER, "citations": [1]}, ensure_ascii=ensure_ascii)
    for cut in range(len(raw) + 1):
        d = AnswerDecoder()
        assert d.feed(raw[:cut]) + d.feed(raw[cut:]) == ANSWER, cut
    d = AnswerDecoder()
    assert "".join(d.feed(ch) for ch in raw) == ANSWER


def test_decoder_stays_silent_when_answer_is_not_first():
    assert AnswerDecoder().feed('{"citations": [1], "answer": "x"}') == ""


def test_decoder_replaces_lone_surrogate_and_stops_on_invalid_escape():
    assert AnswerDecoder().feed('{"answer": "a\\ud800b"}') == "a�b"
    d = AnswerDecoder()
    assert d.feed('{"answer": "a\\qb') == "" and d.feed("c") == ""
