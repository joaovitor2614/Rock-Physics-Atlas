"""Parsing de PDFs com PyMuPDF via LangChain.

Cada página vira um Document; tabelas são extraídas como markdown pelo próprio
PyMuPDF e ficam anexadas ao texto da página (separadas depois, em chunk.py).
"""
from __future__ import annotations

import re
from pathlib import Path

from langchain_community.document_loaders import PyMuPDFLoader
from langchain_core.documents import Document

_RULER = re.compile(r"^[_\-=\s]{20,}$", re.MULTILINE)
_BLANK_RUNS = re.compile(r"\n{3,}")
_TRAILING_WS = re.compile(r"[ \t]+\n")


def clean_text(text: str) -> str:
    """Remove ruídos típicos de PDF (réguas, espaços finais, linhas vazias em excesso)."""
    text = text.replace("�", "")
    text = _RULER.sub("", text)
    text = _TRAILING_WS.sub("\n", text)
    return _BLANK_RUNS.sub("\n\n", text).strip()


def parse_pdf(path: Path) -> list[Document]:
    """Retorna um Document por página, com metadados mínimos e estáveis."""
    pages = PyMuPDFLoader(
        str(path), mode="page", extract_tables="markdown"
    ).load()
    #print('pages', pages)
    #print('pages[0]', pages[0])
    docs: list[Document] = []
    for p in pages:
        text = clean_text(p.page_content)
        #print('text cleaned', text)
        if not text:
            continue
        docs.append(
            Document(
                page_content=text,
                metadata={
                    "doc_id": path.stem,
                    "source_file": path.name,
                    "page": int(p.metadata.get("page", 0)) + 1,  # 1-indexado
                    "total_pages": p.metadata.get("total_pages"),
                    "pdf_title": (p.metadata.get("title") or "").strip(),
                },
            )
        )
        #print('docs[-1]', docs[-1])
    return docs
