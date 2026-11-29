"""Componente generativo: cliente de LLM atrás de uma interface mínima.

Dois provedores, escolhidos no boot do backend (ver `create_llm_client`):
- local (padrão): modelo servido pelo Ollama (https://ollama.com) na própria
  máquina. O JSON Schema do Pydantic vai no campo `format`, e o Ollama restringe
  a geração a esse schema.
- anthropic: API da Anthropic, com structured outputs (`output_config.format`)
  restringindo a resposta ao mesmo schema.

Configuração por variável de ambiente:
    RPA_LLM_PROVIDER   local | anthropic (padrão local)
    RPA_LLM_MODEL      padrão qwen3:14b (local) ou claude-sonnet-5-5 (anthropic)
    OLLAMA_HOST        padrão http://localhost:11434
    RPA_LLM_NUM_CTX    janela de contexto do Ollama, padrão 16384 (cobre o
                       contexto de /api/query; ver app.generation.context)
    ANTHROPIC_API_KEY  obrigatória com RPA_LLM_PROVIDER=anthropic
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Any, Protocol

DEFAULT_HOST = "http://localhost:11434"
DEFAULT_MODEL = "qwen3:14b"
DEFAULT_NUM_CTX = 16384
DEFAULT_ANTHROPIC_MODEL = "claude-sonnet-5-5"
PROVIDERS = ("local", "anthropic")


class LLMError(RuntimeError):
    pass


class LLMConnectionError(LLMError):
    """O provedor não pôde ser alcançado (Ollama fora do ar, rede)."""


class LLMTimeoutError(LLMError):
    """O provedor não respondeu dentro do timeout."""


class LLMInvalidResponseError(LLMError):
    """O provedor respondeu, mas não com um JSON válido para o schema."""


class LLMClient(Protocol):
    model: str

    def complete_json(self, system: str, user: str, schema: dict[str, Any]) -> str:
        """Devolve o texto da resposta, que deve ser um JSON válido para `schema`."""
        ...


class OllamaClient:
    provider = "local"

    def __init__(self, model: str | None = None, host: str | None = None, timeout: float = 600) -> None:
        self.model = model or (os.environ.get("RPA_LLM_MODEL") or DEFAULT_MODEL)
        self.host = (host or (os.environ.get("OLLAMA_HOST") or DEFAULT_HOST)).rstrip("/")
        self.timeout = timeout
        self.num_ctx = int(os.environ.get("RPA_LLM_NUM_CTX") or DEFAULT_NUM_CTX)

    def complete_json(self, system: str, user: str, schema: dict[str, Any]) -> str:
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "format": schema,
            "stream": False,
            # Modelos com raciocínio (ex.: Qwen3) ficam mais lentos e não
            # melhoram a cópia literal de células; desligado por padrão.
            "think": False,
            # Temperatura 0: extração e respostas reproduzíveis. num_ctx cobre
            # o contexto de /api/query (~16 mil caracteres de chunks + prompt).
            "options": {"temperature": 0, "num_ctx": self.num_ctx},
        }
        req = urllib.request.Request(
            f"{self.host}/api/chat",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                body = json.loads(resp.read())
        except urllib.error.HTTPError as e:
            detail = e.read().decode("utf-8", "replace")
            raise LLMError(f"Ollama respondeu {e.code}: {detail}") from e
        except TimeoutError as e:
            raise LLMTimeoutError(f"Ollama não respondeu em {self.timeout:.0f}s ({self.model})") from e
        except urllib.error.URLError as e:
            if isinstance(e.reason, TimeoutError):
                raise LLMTimeoutError(f"Ollama não respondeu em {self.timeout:.0f}s ({self.model})") from e
            raise LLMConnectionError(
                f"Não foi possível conectar ao Ollama em {self.host}. "
                f"Ele está rodando? (ollama serve) Detalhe: {e.reason}"
            ) from e
        return body["message"]["content"]


class AnthropicClient:
    """LLM da Anthropic com saída restrita ao JSON Schema.

    `fallbacks: "default"` faz a própria API refazer a requisição em outro modelo
    se o classificador de segurança recusar o pedido (falsos positivos são raros
    em texto científico, mas sem isso o chunk simplesmente falharia).
    """

    provider = "anthropic"

    def __init__(self, model: str | None = None, api_key: str | None = None, timeout: float = 600) -> None:
        import anthropic

        api_key = api_key or os.environ.get("ANTHROPIC_API_KEY")
        if not api_key:
            raise LLMError(
                "RPA_LLM_PROVIDER=anthropic exige ANTHROPIC_API_KEY. "
                "Defina a variável (ex.: no arquivo .env da raiz) ou use RPA_LLM_PROVIDER=local."
            )
        self.model = model or (os.environ.get("RPA_LLM_MODEL") or DEFAULT_ANTHROPIC_MODEL)
        self._anthropic = anthropic
        self._client = anthropic.Anthropic(api_key=api_key, timeout=timeout)

    def complete_json(self, system: str, user: str, schema: dict[str, Any]) -> str:
        anthropic = self._anthropic
        try:
            response = self._client.beta.messages.create(
                model=self.model,
                max_tokens=16000,
                system=system,
                messages=[{"role": "user", "content": user}],
                output_config={"format": {"type": "json_schema", "schema": anthropic.transform_schema(schema)}},
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
            )
        except anthropic.AuthenticationError as e:
            raise LLMError(f"ANTHROPIC_API_KEY inválida: {e.message}") from e
        except anthropic.APIStatusError as e:
            raise LLMError(f"Anthropic respondeu {e.status_code}: {e.message}") from e
        except anthropic.APITimeoutError as e:
            raise LLMTimeoutError(f"A API da Anthropic não respondeu a tempo: {e}") from e
        except anthropic.APIConnectionError as e:
            raise LLMConnectionError(f"Não foi possível conectar à API da Anthropic: {e}") from e

        if response.stop_reason == "refusal":
            raise LLMError(f"{self.model} recusou o pedido ({response.stop_details})")
        if response.stop_reason == "max_tokens":
            raise LLMError(f"{self.model} atingiu max_tokens antes de terminar o JSON")
        return next(b.text for b in response.content if b.type == "text")


def create_llm_client(provider: str | None = None, model: str | None = None) -> LLMClient:
    """Cria o cliente do provedor escolhido; falha cedo se a configuração for inválida."""
    provider = (provider or os.environ.get("RPA_LLM_PROVIDER") or "local").strip().lower()
    if provider == "local":
        return OllamaClient(model=model)
    if provider == "anthropic":
        return AnthropicClient(model=model)
    raise LLMError(f"RPA_LLM_PROVIDER inválido: {provider!r}. Use um de: {', '.join(PROVIDERS)}")
