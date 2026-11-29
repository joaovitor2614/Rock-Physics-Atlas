"""Sobe o backend FastAPI.

    python backend/run.py                       # modelo de RPA_LLM_MODEL
    python backend/run.py --llm-model qwen3:8b  # outro modelo do Ollama

O LLM é servido pelo Ollama em OLLAMA_HOST; host, modelo e janela de contexto
vêm de variáveis de ambiente ou do .env da raiz (ver app.core.config).
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--llm-model", help="sobrescreve RPA_LLM_MODEL (padrão: qwen3:14b)")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--reload", action="store_true")
    args = ap.parse_args()

    if args.llm_model:
        os.environ["RPA_LLM_MODEL"] = args.llm_model

    import uvicorn

    uvicorn.run("app.main:app", app_dir=str(BACKEND), host=args.host, port=args.port, reload=args.reload)


if __name__ == "__main__":
    main()
