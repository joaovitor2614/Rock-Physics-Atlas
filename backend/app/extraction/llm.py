"""Cliente de LLM atrás de uma interface mínima, para trocar e comparar modelos.

O padrão é um modelo local servido pelo Ollama (https://ollama.com), com saída
estruturada: o JSON Schema do Pydantic vai no campo `format`, e o Ollama
restringe a geração a esse schema.

Configuração por variável de ambiente:
    OLLAMA_HOST    padrão http://localhost:11434
    RPA_LLM_MODEL  padrão qwen3:14b (cabe em 16 GB de VRAM com quantização Q4)
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Any, Protocol

DEFAULT_HOST = "http://localhost:11434"
DEFAULT_MODEL = "qwen3:14b"


class LLMError(RuntimeError):
    pass


class LLMClient(Protocol):
    model: str

    def complete_json(self, system: str, user: str, schema: dict[str, Any]) -> str:
        """Devolve o texto da resposta, que deve ser um JSON válido para `schema`."""
        ...


class OllamaClient:
    def __init__(self, model: str | None = None, host: str | None = None, timeout: float = 600) -> None:
        self.model = model or os.environ.get("RPA_LLM_MODEL", DEFAULT_MODEL)
        self.host = (host or os.environ.get("OLLAMA_HOST", DEFAULT_HOST)).rstrip("/")
        self.timeout = timeout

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
            # Temperatura 0: extração deve ser reproduzível. num_ctx cobre o
            # maior chunk de tabela (~3000 caracteres) mais o prompt.
            "options": {"temperature": 0, "num_ctx": 8192},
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
        except urllib.error.URLError as e:
            raise LLMError(
                f"Não foi possível conectar ao Ollama em {self.host}. "
                f"Ele está rodando? (ollama serve) Detalhe: {e.reason}"
            ) from e
        return body["message"]["content"]
