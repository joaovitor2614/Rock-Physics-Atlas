"""Chunking consciente de estrutura para artigos de física de rochas.

Estratégia (conforme o README: "por seção e por tabela, legenda como metadado"):

1. Tabelas viram chunks próprios (type="table"), nunca misturados com prosa.
   Tabelas grandes são divididas por linhas, repetindo o cabeçalho em cada parte.
   A legenda ("Table 2: ...") é anexada como metadado e ao início do chunk.
2. A prosa é dividida em seções detectadas por cabeçalho (Introduction, Methods,
   Results...). A seção vira metadado e prefixo do chunk, o que ajuda a distinguir
   valores medidos (Results) de valores citados (Introduction).
3. Dentro de cada seção, RecursiveCharacterTextSplitter com separadores
   parágrafo > linha > frase, chunk de ~1200 caracteres e overlap de 150.
   Parágrafos inteiros são preservados sempre que cabem, pois um valor numérico
   e suas condições costumam estar na mesma frase ou parágrafo.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

PROSE_CHUNK_SIZE = 1200
PROSE_OVERLAP = 150
TABLE_MAX_CHARS = 3000

# Cabeçalhos: "1. Introduction", "2.1 Methodology", "RESULTS", "Conclusões" etc.
_SECTION_NAMES = (
    r"abstract|resumo|introduction|introdu[çc][ãa]o|methodology|methods?|"
    r"metodologia|materials? and methods?|data(?:set)?|results?|resultados?|"
    r"discussion|discuss[ãa]o|conclusions?|conclus[õo]es|conclus[ãa]o|"
    r"acknowledg(?:e)?ments?|agradecimentos|references|refer[êe]ncias"
)
_NAMED_HEADING = re.compile(
    rf"^\s*(?:(?:\d{{1,2}}(?:\.\d)?|[IVX]+)[.)]?\s+)?({_SECTION_NAMES})\s*$",
    re.IGNORECASE,
)
# Cabeçalho numerado genérico ("2.1 Rock physics model"): sem dígitos, vírgulas
# ou pontuação no título e curto, para não confundir com "2.13 to 2.75 g/cm3".
_NUMBERED_HEADING = re.compile(
    r"^\s*\d{1,2}(?:\.\d)?\.?\s+[A-ZÁÉÍÓÚÂÊÔÃÕÇ][^\d,;:()=/\n]{2,60}$"
)


def _is_heading(line: str) -> bool:
    s = line.strip()
    return len(s) < 90 and bool(_NAMED_HEADING.match(s) or _NUMBERED_HEADING.match(s))
_CAPTION = re.compile(r"^\s*(?:table|tabela)\s+[\dIVX]+[.:\-–]?.*$", re.IGNORECASE)
_TABLE_LINE = re.compile(r"^\s*\|.*\|\s*$")
_SEPARATOR_ROW = re.compile(r"^\s*\|[\s:\-|]+\|\s*$")


@dataclass
class _Block:
    kind: str  # "prose" | "table"
    text: str


def _split_blocks(page_text: str) -> list[_Block]:
    """Separa a página em blocos de prosa e blocos de tabela markdown."""
    blocks: list[_Block] = []
    buf: list[str] = []
    in_table = False

    def flush() -> None:
        if buf:
            blocks.append(_Block("table" if in_table else "prose", "\n".join(buf).strip()))
            buf.clear()

    for line in page_text.splitlines():
        is_table = bool(_TABLE_LINE.match(line))
        if is_table != in_table:
            flush()
            in_table = is_table
        buf.append(line)
    flush()
    return [b for b in blocks if b.text]


def _split_table(table_md: str) -> list[str]:
    """Divide tabelas grandes por linhas, repetindo o cabeçalho."""
    if len(table_md) <= TABLE_MAX_CHARS:
        return [table_md]
    lines = table_md.splitlines()
    header_end = 2 if len(lines) > 1 and _SEPARATOR_ROW.match(lines[1]) else 1
    header, rows = lines[:header_end], lines[header_end:]
    parts, cur, size = [], [], 0
    for row in rows:
        if cur and size + len(row) > TABLE_MAX_CHARS:
            parts.append("\n".join(header + cur))
            cur, size = [], 0
        cur.append(row)
        size += len(row) + 1
    if cur:
        parts.append("\n".join(header + cur))
    return parts


def _is_empty_table(table_md: str) -> bool:
    cells = [c.strip() for c in re.split(r"\|", table_md) if c.strip()]
    cells = [c for c in cells if not re.fullmatch(r"[:\-\s]+", c)]
    return len(cells) < 4


def _last_caption(prose: str) -> str | None:
    for line in reversed(prose.splitlines()):
        if _CAPTION.match(line):
            return line.strip()
    return None


def _split_sections(prose: str, current: str) -> list[tuple[str, str]]:
    """Quebra a prosa em (seção, texto) conforme cabeçalhos encontrados."""
    out: list[tuple[str, str]] = []
    buf: list[str] = []
    for line in prose.splitlines():
        if _is_heading(line):
            if buf:
                out.append((current, "\n".join(buf).strip()))
                buf = []
            current = line.strip()
            continue
        buf.append(line)
    if buf:
        out.append((current, "\n".join(buf).strip()))
    return [(s, t) for s, t in out if t]


def chunk_pages(pages: list[Document]) -> list[Document]:
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=PROSE_CHUNK_SIZE,
        chunk_overlap=PROSE_OVERLAP,
        separators=["\n\n", "\n", ". ", "; ", " ", ""],
        keep_separator="end",
        add_start_index=True,
    )
    chunks: list[Document] = []
    section = "Front matter"
    last_caption: str | None = None
    counters = {"prose": 0, "table": 0}

    for page in pages:
        base_meta = dict(page.metadata)
        for block in _split_blocks(page.page_content):
            if block.kind == "table":
                if _is_empty_table(block.text):
                    continue
                for part in _split_table(block.text):
                    counters["table"] += 1
                    text = f"{last_caption}\n{part}" if last_caption else part
                    chunks.append(
                        Document(
                            page_content=text,
                            metadata={
                                **base_meta,
                                "type": "table",
                                "section": section,
                                "caption": last_caption,
                                "chunk_id": f"{base_meta['doc_id']}:t{counters['table']}",
                            },
                        )
                    )
                continue

            cap = _last_caption(block.text)
            if cap:
                last_caption = cap
            for sec, text in _split_sections(block.text, section):
                section = sec
                for piece in splitter.split_documents([Document(page_content=text, metadata=base_meta)]):
                    counters["prose"] += 1
                    piece.page_content = f"[{section}]\n{piece.page_content}"
                    piece.metadata.update(
                        {
                            "type": "text",
                            "section": section,
                            "caption": None,
                            "chunk_id": f"{base_meta['doc_id']}:p{counters['prose']}",
                        }
                    )
                    chunks.append(piece)
    return chunks
