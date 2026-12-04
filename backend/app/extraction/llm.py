"""Componente generativo: cliente do Ollama atrás de uma interface mínima.

O LLM roda no Ollama (https://ollama.com), fora deste processo: na própria
máquina ou, com Docker, no host (o container o acessa por host.docker.internal).
O JSON Schema do Pydantic vai no campo `format`, e o Ollama restringe a geração
a esse schema.

Configuração (ver app.core.config):
    OLLAMA_HOST       endereço do Ollama
    RPA_LLM_MODEL     modelo servido pelo Ollama
    RPA_LLM_NUM_CTX   janela de contexto, em tokens

Erros: app.core.exceptions.llm.exceptions.
"""
from __future__ import annotations

import http.client
import json
import urllib.error
import urllib.request
from collections.abc import Generator, Iterator
from contextlib import contextmanager
from typing import Any, Protocol

from app.core.config import get_settings
from app.core.exceptions.llm.exceptions import LLMConnectionError, LLMError, LLMTimeoutError


class LLMClient(Protocol):
    model: str

    def complete_json(self, system: str, user: str, schema: dict[str, Any]) -> str:
        """Devolve o texto da resposta, que deve ser um JSON válido para `schema`."""
        ...

    def stream_json(self, system: str, user: str, schema: dict[str, Any]) -> Generator[str, None, None]:
        """Como `complete_json`, mas entrega o texto em fragmentos, à medida que é gerado.

        Fechar o gerador encerra a geração.
        """
        ...


class OllamaClient:
    def __init__(self, model: str | None = None, host: str | None = None, timeout: float = 600) -> None:
        settings = get_settings()
        self.model = model or settings.llm_model
        self.host = (host or settings.ollama_host).rstrip("/")
        self.num_ctx = settings.llm_num_ctx
        self.timeout = timeout

    def complete_json(self, system: str, user: str, schema: dict[str, Any]) -> str:
        with self._chat(self._payload(system, user, schema, stream=False)) as resp:
            body = json.loads(resp.read())
        return body["message"]["content"]

    def stream_json(self, system: str, user: str, schema: dict[str, Any]) -> Generator[str, None, None]:
        # Com stream, o Ollama responde em NDJSON: um objeto por linha, o último
        # com "done": true. O timeout vale para cada leitura, não para o total.
        with self._chat(self._payload(system, user, schema, stream=True)) as resp:
            for line in resp:
                try:
                    part = json.loads(line)
                except ValueError:
                    break  # linha cortada: a conexão caiu no meio
                if part.get("error"):
                    raise LLMError(f"Ollama falhou durante a geração: {part['error']}")
                content = (part.get("message") or {}).get("content")
                if content:
                    yield content
                if part.get("done"):
                    return
            raise LLMConnectionError(f"O Ollama encerrou a resposta antes do fim ({self.model})")

    def _payload(self, system: str, user: str, schema: dict[str, Any], *, stream: bool) -> dict[str, Any]:
        return {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "format": schema,
            "stream": stream,
            # Modelos com raciocínio (ex.: Qwen3) ficam mais lentos e não
            # melhoram a cópia literal de células; desligado por padrão.
            "think": False,
            # Temperatura 0: respostas reproduzíveis. num_ctx cobre
            # o contexto de /api/query (~16 mil caracteres de chunks + prompt).
            "options": {"temperature": 0, "num_ctx": self.num_ctx},
        }

    @contextmanager
    def _chat(self, payload: dict[str, Any]) -> Iterator[http.client.HTTPResponse]:
        """POST /api/chat; traduz falhas de transporte, na abertura ou na leitura."""
        req = urllib.request.Request(
            f"{self.host}/api/chat",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                yield resp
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
        except (OSError, http.client.HTTPException) as e:
            raise LLMConnectionError(f"A conexão com o Ollama em {self.host} caiu: {e}") from e


def create_llm_client(model: str | None = None) -> LLMClient:
    """Cria o cliente do Ollama. Não abre conexão: o Ollama só é chamado na primeira pergunta."""
    return OllamaClient(model=model)
