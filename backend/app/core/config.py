"""Configuração do backend por variáveis de ambiente.

Ordem de precedência: variável de ambiente > arquivo .env da raiz > padrão
abaixo. Os mesmos padrões estão no .env.example e no docker-compose.yml; no
Docker, o compose define OLLAMA_HOST para o Ollama da máquina
(http://host.docker.internal:11434).

Variáveis vazias contam como ausentes: o docker-compose passa VAR="" quando a
variável não foi definida no shell nem no .env.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT / ".env",
        env_file_encoding="utf-8",
        env_ignore_empty=True,
        extra="ignore",
    )

    ollama_host: str = Field("http://localhost:11434", validation_alias="OLLAMA_HOST")
    llm_model: str = Field("qwen3:14b", validation_alias="RPA_LLM_MODEL")
    # Janela de contexto do Ollama, em tokens: cobre o contexto de /api/query
    # (ver app.generation.context) com folga para o prompt e a resposta.
    llm_num_ctx: int = Field(16384, validation_alias="RPA_LLM_NUM_CTX")


@lru_cache
def get_settings() -> Settings:
    """Lida uma vez por processo. Nos testes: `get_settings.cache_clear()`."""
    return Settings()
