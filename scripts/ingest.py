"""Parseia e faz chunking dos PDFs em source/articles -> data/parsed/<doc>.jsonl.

Uso: python scripts/ingest.py [pasta_de_pdfs]
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.ingestion.chunk import chunk_pages  # noqa: E402
from app.ingestion.parse import parse_pdf  # noqa: E402


def main() -> None:
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "source" / "articles"
    out_dir = ROOT / "data" / "parsed"
    out_dir.mkdir(parents=True, exist_ok=True)
    
    for pdf in sorted(src.glob("*.pdf")):
        pages = parse_pdf(pdf)
        print('pages[4]', pages[4])
        chunks = chunk_pages(pages)
        with (out_dir / f"{pdf.stem}.jsonl").open("w", encoding="utf-8") as f:
            for c in chunks:
                f.write(
                    json.dumps({"text": c.page_content, "metadata": c.metadata}, ensure_ascii=False)
                    + "\n"
                )
        kinds = Counter(c.metadata["type"] for c in chunks)
        print(f"{pdf.name[:60]:60} páginas={len(pages):3} chunks={len(chunks):4} {dict(kinds)}")


if __name__ == "__main__":
    main()
