"""Configuração isolada por teste: sem o .env da máquina e sem cache entre testes."""
import pytest

from app.core.config import Settings, get_settings


@pytest.fixture(autouse=True)
def isolated_settings(monkeypatch: pytest.MonkeyPatch):
    # O .env local do desenvolvedor não pode mudar o resultado dos testes.
    monkeypatch.setitem(Settings.model_config, "env_file", None)
    for var in ("OLLAMA_HOST", "RPA_LLM_MODEL", "RPA_LLM_NUM_CTX"):
        monkeypatch.delenv(var, raising=False)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()
