"""Extrai valores dos chunks de tabela com um LLM local (Ollama).

Entrada:  data/parsed/<doc>.jsonl          (gerado por scripts/ingest.py)
Saída:    data/extracted/<modelo>/<doc>.jsonl   um Record por linha

Uso:
    uv run python scripts/extract.py [--doc PREFIXO] [--limit N] [--model NOME] [--all-chunks]

A saída fica separada por modelo para comparar modelos contra o gold set.
Só os chunks de tabela são processados por padrão; --all-chunks inclui a prosa.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from langchain_core.documents import Document  # noqa: E402

from app.extraction.extract import extract_chunk  # noqa: E402
from app.extraction.llm import LLMError, OllamaClient  # noqa: E402


def load_chunks(path: Path) -> list[Document]:
    with path.open(encoding="utf-8") as f:
        return [Document(page_content=d["text"], metadata=d["metadata"]) for d in map(json.loads, f)]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--doc", help="processa só documentos cujo nome começa com este prefixo")
    ap.add_argument("--limit", type=int, help="máximo de chunks por documento")
    ap.add_argument("--model", help="modelo do Ollama (padrão: RPA_LLM_MODEL ou qwen3:14b)")
    ap.add_argument("--all-chunks", action="store_true", help="inclui chunks de prosa")
    args = ap.parse_args()

    client = OllamaClient(model=args.model)
    out_dir = ROOT / "data" / "extracted" / re.sub(r"[^\w.-]", "_", client.model)
    out_dir.mkdir(parents=True, exist_ok=True)
    print(f"modelo {client.model} -> {out_dir.relative_to(ROOT)}")

    for path in sorted((ROOT / "data" / "parsed").glob("*.jsonl")):
        if args.doc and not path.stem.startswith(args.doc):
            continue
        chunks = [c for c in load_chunks(path) if args.all_chunks or c.metadata["type"] == "table"]
        if args.limit:
            chunks = chunks[: args.limit]
        if not chunks:
            continue

        statuses: Counter[str] = Counter()
        t0 = time.perf_counter()
        with (out_dir / path.name).open("w", encoding="utf-8") as f:
            for chunk in chunks:
                try:
                    records = extract_chunk(chunk, client)
                except LLMError as e:
                    sys.exit(str(e))
                except ValueError as e:
                    print(f"  ! {e}")
                    statuses["erro_llm"] += 1
                    continue
                for r in records:
                    f.write(r.model_dump_json() + "\n")
                    statuses[r.status] += 1
        print(f"{path.stem[:60]:60} chunks={len(chunks):3} {dict(statuses)} {time.perf_counter() - t0:.0f}s")


if __name__ == "__main__":
    main()
