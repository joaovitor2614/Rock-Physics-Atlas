"""Erros do componente generativo (cliente do Ollama, ver app.extraction.llm).

Os routers traduzem cada tipo num status HTTP (ver app.routers.query).
"""


class LLMError(RuntimeError):
    """Erro genérico do LLM (HTTP de erro do Ollama, configuração inválida)."""


class LLMConnectionError(LLMError):
    """O Ollama não pôde ser alcançado (fora do ar, host errado, rede)."""


class LLMTimeoutError(LLMError):
    """O Ollama não respondeu dentro do timeout."""


class LLMInvalidResponseError(LLMError):
    """O LLM respondeu, mas não com um JSON válido para o schema."""
