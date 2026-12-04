"""Cliente do Ollama e sua configuração por ambiente (sem rede: urlopen falso)."""
import io
import json
import urllib.error
from pathlib import Path

import pytest

from app.core.config import Settings, get_settings
from app.core.exceptions.llm.exceptions import LLMConnectionError, LLMError, LLMTimeoutError
from app.extraction import llm as llm_mod
from app.extraction.llm import OllamaClient, create_llm_client
from app.schemas.generation import GeneratedAnswer


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def test_defaults_when_env_is_missing_or_empty(monkeypatch: pytest.MonkeyPatch):
    # O docker-compose passa VAR="" quando a variável não foi definida.
    monkeypatch.setenv("RPA_LLM_MODEL", "")
    monkeypatch.setenv("OLLAMA_HOST", "")
    client = create_llm_client()
    assert isinstance(client, OllamaClient)
    assert (client.model, client.host, client.num_ctx) == ("qwen3:14b", "http://localhost:11434", 16384)


def test_env_overrides_defaults(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("OLLAMA_HOST", "http://ollama.lan:11434/")
    monkeypatch.setenv("RPA_LLM_MODEL", "qwen3:8b")
    monkeypatch.setenv("RPA_LLM_NUM_CTX", "8192")
    client = create_llm_client()
    assert (client.model, client.host, client.num_ctx) == ("qwen3:8b", "http://ollama.lan:11434", 8192)
    # O argumento explícito vence o ambiente.
    assert create_llm_client(model="llama3.1:8b").model == "llama3.1:8b"


def test_env_file_is_read(tmp_path: Path):
    env = tmp_path / ".env"
    env.write_text("OLLAMA_HOST=http://gpu-box:11434\nRPA_LLM_MODEL=qwen3:32b\n", encoding="utf-8")
    s = Settings(_env_file=env)
    assert (s.ollama_host, s.llm_model) == ("http://gpu-box:11434", "qwen3:32b")


def test_settings_are_cached_until_cleared(monkeypatch: pytest.MonkeyPatch):
    assert get_settings() is get_settings()
    monkeypatch.setenv("RPA_LLM_MODEL", "outro")
    assert get_settings().llm_model == "qwen3:14b"
    get_settings.cache_clear()
    assert get_settings().llm_model == "outro"


def test_complete_json_sends_schema_and_returns_content(monkeypatch: pytest.MonkeyPatch):
    sent = {}

    def fake_urlopen(req, timeout):
        sent["url"], sent["timeout"] = req.full_url, timeout
        sent["payload"] = json.loads(req.data)
        return FakeResponse(json.dumps({"message": {"content": '{"values": []}'}}).encode())

    monkeypatch.setattr(llm_mod.urllib.request, "urlopen", fake_urlopen)
    schema = GeneratedAnswer.model_json_schema()
    out = OllamaClient(host="http://h:1").complete_json("sys", "user", schema)

    assert out == '{"values": []}'
    assert sent["url"] == "http://h:1/api/chat"
    p = sent["payload"]
    assert p["format"] == schema and p["stream"] is False and p["think"] is False
    assert p["options"] == {"temperature": 0, "num_ctx": 16384}
    assert p["messages"] == [{"role": "system", "content": "sys"}, {"role": "user", "content": "user"}]


@pytest.mark.parametrize(
    "error, expected",
    [
        (urllib.error.URLError(ConnectionRefusedError("recusado")), LLMConnectionError),
        (urllib.error.URLError(TimeoutError()), LLMTimeoutError),
        (TimeoutError(), LLMTimeoutError),
        (urllib.error.HTTPError("http://h/api/chat", 404, "nf", {}, io.BytesIO(b"model not found")), LLMError),
    ],
)
def test_transport_errors_are_mapped(monkeypatch: pytest.MonkeyPatch, error: Exception, expected: type):
    def fake_urlopen(req, timeout):
        raise error

    monkeypatch.setattr(llm_mod.urllib.request, "urlopen", fake_urlopen)
    with pytest.raises(expected):
        OllamaClient().complete_json("sys", "user", {})


def _ndjson(*parts: dict) -> bytes:
    return "".join(json.dumps(p) + "\n" for p in parts).encode()


def _part(content: str, done: bool = False) -> dict:
    return {"message": {"content": content}, "done": done}


def test_stream_json_sends_schema_and_yields_fragments(monkeypatch: pytest.MonkeyPatch):
    sent = {}

    def fake_urlopen(req, timeout):
        sent["payload"] = json.loads(req.data)
        return FakeResponse(_ndjson(_part('{"a'), _part('": 1}'), _part("", done=True)))

    monkeypatch.setattr(llm_mod.urllib.request, "urlopen", fake_urlopen)
    schema = GeneratedAnswer.model_json_schema()

    assert list(OllamaClient().stream_json("sys", "user", schema)) == ['{"a', '": 1}']
    p = sent["payload"]
    assert p["stream"] is True and p["think"] is False and p["format"] == schema


@pytest.mark.parametrize(
    "body, expected",
    [
        (_ndjson(_part("x"), {"error": "out of memory"}), LLMError),
        (_ndjson(_part("x")), LLMConnectionError),  # acabou sem "done"
        (_ndjson(_part("x")) + b'{"mess', LLMConnectionError),  # linha cortada
    ],
)
def test_stream_json_fails_on_broken_stream(monkeypatch: pytest.MonkeyPatch, body: bytes, expected: type):
    monkeypatch.setattr(llm_mod.urllib.request, "urlopen", lambda req, timeout: FakeResponse(body))
    stream = OllamaClient().stream_json("sys", "user", {})
    assert next(stream) == "x"
    with pytest.raises(expected) as e:
        next(stream)
    assert type(e.value) is expected


@pytest.mark.parametrize(
    "error, expected",
    [(TimeoutError(), LLMTimeoutError), (ConnectionResetError("reset"), LLMConnectionError)],
)
def test_stream_json_maps_errors_while_reading(monkeypatch: pytest.MonkeyPatch, error: Exception, expected: type):
    class Broken(FakeResponse):
        def __next__(self):
            raise error

    monkeypatch.setattr(llm_mod.urllib.request, "urlopen", lambda req, timeout: Broken())
    with pytest.raises(expected):
        list(OllamaClient().stream_json("sys", "user", {}))


def test_closing_stream_json_closes_the_connection(monkeypatch: pytest.MonkeyPatch):
    class Closing(FakeResponse):
        def __exit__(self, *exc):  # como o HTTPResponse real
            self.close()
            return False

    response = Closing(_ndjson(_part("x"), _part("y"), _part("", done=True)))
    monkeypatch.setattr(llm_mod.urllib.request, "urlopen", lambda req, timeout: response)
    stream = OllamaClient().stream_json("sys", "user", {})
    next(stream)
    stream.close()
    assert response.closed
