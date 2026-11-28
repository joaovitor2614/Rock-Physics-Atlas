"""Escolha do provedor de LLM e o cliente da Anthropic (sem rede: SDK falso)."""
from types import SimpleNamespace

import pytest

from app.extraction.llm import AnthropicClient, LLMError, OllamaClient, create_llm_client
from app.schemas.record import ChunkExtraction


class FakeMessages:
    def __init__(self, response: SimpleNamespace) -> None:
        self.response = response
        self.kwargs: dict = {}

    def create(self, **kwargs) -> SimpleNamespace:
        self.kwargs = kwargs
        return self.response


def _client(monkeypatch: pytest.MonkeyPatch, stop_reason: str = "end_turn", text: str = '{"values": []}'):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-teste")
    monkeypatch.delenv("RPA_LLM_MODEL", raising=False)
    client = AnthropicClient()
    response = SimpleNamespace(
        stop_reason=stop_reason,
        stop_details=None,
        content=[SimpleNamespace(type="thinking", thinking=""), SimpleNamespace(type="text", text=text)],
    )
    messages = FakeMessages(response)
    client._client = SimpleNamespace(beta=SimpleNamespace(messages=messages))
    return client, messages


def test_factory_picks_provider(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-teste")
    monkeypatch.delenv("RPA_LLM_PROVIDER", raising=False)
    assert isinstance(create_llm_client(), OllamaClient)
    assert isinstance(create_llm_client("anthropic"), AnthropicClient)
    monkeypatch.setenv("RPA_LLM_PROVIDER", " Anthropic ")
    assert isinstance(create_llm_client(), AnthropicClient)


def test_anthropic_requires_api_key(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    with pytest.raises(LLMError, match="ANTHROPIC_API_KEY"):
        create_llm_client("anthropic")


def test_anthropic_default_and_custom_model(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-teste")
    monkeypatch.delenv("RPA_LLM_MODEL", raising=False)
    assert AnthropicClient().model == "claude-sonnet-5-5"
    assert create_llm_client("anthropic", model="claude-opus-5-5").model == "claude-opus-5-5"


def test_anthropic_complete_json_sends_schema_and_returns_text(monkeypatch: pytest.MonkeyPatch):
    client, messages = _client(monkeypatch)
    out = client.complete_json("sys", "user text", ChunkExtraction.model_json_schema())

    assert out == '{"values": []}'
    kw = messages.kwargs
    assert kw["model"] == "claude-sonnet-5-5"
    assert kw["system"] == "sys"
    assert kw["messages"] == [{"role": "user", "content": "user text"}]
    fmt = kw["output_config"]["format"]
    assert fmt["type"] == "json_schema"
    # transform_schema deixa o schema no formato estrito que a API exige.
    assert fmt["schema"]["additionalProperties"] is False
    assert kw["fallbacks"] == "default"


@pytest.mark.parametrize("stop_reason", ["refusal", "max_tokens"])
def test_anthropic_incomplete_answers_raise(monkeypatch: pytest.MonkeyPatch, stop_reason: str):
    client, _ = _client(monkeypatch, stop_reason=stop_reason)
    with pytest.raises(LLMError):
        client.complete_json("sys", "user", ChunkExtraction.model_json_schema())


def test_empty_model_env_falls_back_to_default(monkeypatch: pytest.MonkeyPatch):
    # O docker-compose passa RPA_LLM_MODEL="" quando a variável não foi definida.
    monkeypatch.setenv("RPA_LLM_MODEL", "")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-teste")
    assert create_llm_client("local").model == "qwen3:14b"
    assert create_llm_client("anthropic").model == "claude-sonnet-5-5"
