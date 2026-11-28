"""Sobe o backend com a escolha do componente generativo como flag.

    python backend/run.py --llm-provider local       # Ollama na máquina (padrão)
    python backend/run.py --llm-provider anthropic   # exige ANTHROPIC_API_KEY

A flag vira a variável RPA_LLM_PROVIDER, lida no startup do FastAPI; sem a flag
vale a variável (ou "local"). Com provedor inválido, ou anthropic sem chave, o
boot falha.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND))

from app.extraction.llm import PROVIDERS  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--llm-provider", choices=PROVIDERS, default=os.environ.get("RPA_LLM_PROVIDER") or "local")
    ap.add_argument("--llm-model", help="padrão: qwen3:14b (local) ou claude-sonnet-5-5 (anthropic)")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--reload", action="store_true")
    args = ap.parse_args()

    os.environ["RPA_LLM_PROVIDER"] = args.llm_provider
    if args.llm_model:
        os.environ["RPA_LLM_MODEL"] = args.llm_model

    import uvicorn

    uvicorn.run("app.main:app", app_dir=str(BACKEND), host=args.host, port=args.port, reload=args.reload)


if __name__ == "__main__":
    main()
