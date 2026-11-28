"""Pipeline de ingestão: PDF -> páginas -> chunks -> embeddings.

Saídas:
    data/parsed/<doc>.jsonl      um chunk por linha (texto + metadados)
    data/embeddings/<doc>.npz    vetores bge-m3 (denso + esparso), mesma ordem

Uso:
    uv run python scripts/ingest.py [pasta_de_pdfs] [--data-dir PASTA] [--no-embed] [--force-embed]

As saídas vão para data/ na raiz (ou RPA_DATA_DIR, ou --data-dir).

Documentos cujo chunking não mudou desde a última execução não são re-embedados
(a menos que --force-embed seja passado).
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.core.chunk import data_dir  # noqa: E402
from app.ingestion.chunk import chunk_pages  # noqa: E402
from app.ingestion.parse import parse_pdf  # noqa: E402


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src", nargs="?", type=Path, default=ROOT / "source" / "articles")
    ap.add_argument("--data-dir", type=Path, default=None, help="padrão: RPA_DATA_DIR ou data/")
    ap.add_argument("--no-embed", action="store_true", help="só parsing e chunking")
    ap.add_argument("--force-embed", action="store_true", help="re-embeda mesmo sem mudanças")
    args = ap.parse_args(argv)

    out = args.data_dir or data_dir()
    parsed_dir = out / "parsed"
    emb_dir = out / "embeddings"
    parsed_dir.mkdir(parents=True, exist_ok=True)

    embedder = None  # carregado só se algum documento precisar ser embedado

    for pdf in sorted(args.src.glob("*.pdf")):
        pages = parse_pdf(pdf)
        chunks = chunk_pages(pages)
        with (parsed_dir / f"{pdf.stem}.jsonl").open("w", encoding="utf-8") as f:
            for c in chunks:
                f.write(
                    json.dumps({"text": c.page_content, "metadata": c.metadata}, ensure_ascii=False)
                    + "\n"
                )
        kinds = Counter(c.metadata["type"] for c in chunks)
        status = ""

        if not args.no_embed:
            from app.ingestion import embed

            out_path = emb_dir / f"{pdf.stem}.npz"
            fp = embed.fingerprint([embed.embedding_text(c) for c in chunks])
            if not args.force_embed and embed.is_up_to_date(out_path, fp):
                status = "emb=cache"
            else:
                if embedder is None:
                    embedder = embed.Embedder()
                    print(f"bge-m3 carregado em {embedder.device}")
                t0 = time.perf_counter()
                embed.embed_chunks(chunks, embedder, out_path)
                status = f"emb={time.perf_counter() - t0:.1f}s"

        print(f"{pdf.name[:60]:60} páginas={len(pages):3} chunks={len(chunks):4} {dict(kinds)} {status}")


if __name__ == "__main__":
    main()
