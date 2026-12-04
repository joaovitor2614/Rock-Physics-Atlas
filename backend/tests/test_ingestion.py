"""Testes da fase de ingestão: PDF -> páginas -> chunks -> embeddings.

Cobrem o que test_embed.py não cobre: parse.py, chunk.py, a gravação e leitura
dos embeddings e app.ingestion.pipeline. Nenhum teste carrega o bge-m3:
o Embedder é substituído por um falso determinístico.
"""
import json
from collections.abc import Sequence
from pathlib import Path

import numpy as np
import pymupdf
import pytest
from langchain_core.documents import Document

from app.core.chunk import ChunkManager
from app.core.exceptions.ingestion.exceptions import DocumentNotFoundError
from app.ingestion import chunk as chunk_mod
from app.ingestion import embed, pipeline
from app.ingestion.chunk import (
    TABLE_MAX_CHARS,
    _is_empty_table,
    _is_heading,
    _last_caption,
    _split_blocks,
    _split_sections,
    _split_table,
    chunk_pages,
)
from app.ingestion.parse import clean_text, parse_pdf

ROOT = Path(__file__).resolve().parents[2]


def _page(text: str, page: int = 1, doc_id: str = "doc") -> Document:
    return Document(
        page_content=text,
        metadata={"doc_id": doc_id, "source_file": f"{doc_id}.pdf", "page": page, "total_pages": 3, "pdf_title": ""},
    )


def _write_pdf(path: Path, pages: list[str]) -> Path:
    doc = pymupdf.open()
    for text in pages:
        page = doc.new_page()
        if text:
            page.insert_text((72, 72), text, fontsize=11)
    doc.set_metadata({"title": "  Rock Physics Test  "})
    doc.save(path)
    doc.close()
    return path


class FakeEmbedder:
    """Mesma saída do Embedder.encode, derivada só do texto (sem modelo)."""

    device = "cpu"

    def __init__(self) -> None:
        self.calls = 0

    def encode(self, texts: Sequence[str]) -> dict[str, np.ndarray]:
        self.calls += 1
        dense = np.zeros((len(texts), 1024), dtype=np.float32)
        indptr, toks, ws = [0], [], []
        for i, t in enumerate(texts):
            dense[i, len(t) % 1024] = 1.0
            for tok in sorted({len(w) for w in t.split()}):
                toks.append(tok)
                ws.append(0.1 * tok)
            indptr.append(len(toks))
        return {
            "dense": dense,
            "sparse_indptr": np.asarray(indptr, dtype=np.int64),
            "sparse_tokens": np.asarray(toks, dtype=np.int32),
            "sparse_weights": np.asarray(ws, dtype=np.float32),
        }


# --- parse.py --------------------------------------------------------------------

def test_clean_text_removes_pdf_noise():
    raw = "Title  \n" + "_" * 30 + "\nline� one\t\n\n\n\n\nnext"
    assert clean_text(raw) == "Title\n\nline one\n\nnext"


def test_clean_text_keeps_short_dashes_and_values():
    assert clean_text("Vp = 3.8 - 4.2 km/s\n-----") == "Vp = 3.8 - 4.2 km/s\n-----"


def test_parse_pdf_one_document_per_non_empty_page(tmp_path: Path):
    pdf = _write_pdf(tmp_path / "Artigo X.pdf", ["Introduction", "", "Results Vp = 3.8 km/s"])
    pages = parse_pdf(pdf)

    assert [p.metadata["page"] for p in pages] == [1, 3]  # página vazia some; 1-indexado
    assert "Vp = 3.8 km/s" in pages[1].page_content
    meta = pages[0].metadata
    assert meta["doc_id"] == "Artigo X"
    assert meta["source_file"] == "Artigo X.pdf"
    assert meta["total_pages"] == 3
    assert meta["pdf_title"] == "Rock Physics Test"


# --- chunk.py: blocos, tabelas, legendas e seções ------------------------------

def test_split_blocks_separates_prose_and_tables():
    text = "Some prose\n| a | b |\n|---|---|\n| 1 | 2 |\nMore prose"
    blocks = _split_blocks(text)
    assert [b.kind for b in blocks] == ["prose", "table", "prose"]
    assert blocks[1].text == "| a | b |\n|---|---|\n| 1 | 2 |"


def test_split_table_keeps_small_tables_whole():
    table = "| a | b |\n|---|---|\n| 1 | 2 |"
    assert _split_table(table) == [table]


def test_split_table_repeats_header_in_each_part():
    header = "| sample | vp |\n|---|---|"
    rows = [f"| s{i:04d} | {'9' * 40} |" for i in range(200)]
    table = "\n".join([header, *rows])
    assert len(table) > TABLE_MAX_CHARS

    parts = _split_table(table)
    assert len(parts) > 1
    assert all(p.startswith(header + "\n") for p in parts)
    assert all(len(p) <= TABLE_MAX_CHARS + len(header) + 1 for p in parts)
    body = [line for p in parts for line in p.splitlines()[2:]]
    assert body == rows  # nenhuma linha perdida nem duplicada


def test_empty_table_detection():
    assert _is_empty_table("| | |\n|---|---|\n| a | |")
    assert not _is_empty_table("| rock | vp |\n|---|---|\n| sandstone | 3.8 |")


def test_last_caption_picks_the_latest():
    prose = "Table 1: Old\ntext\nTabela 2 - Propriedades das amostras\nmore"
    assert _last_caption(prose) == "Tabela 2 - Propriedades das amostras"
    assert _last_caption("no caption here") is None


@pytest.mark.parametrize(
    "line",
    ["1. Introduction", "RESULTS", "Conclusões", "2.1 Rock physics model", "IV. Discussion", "Agradecimentos"],
)
def test_heading_detection(line: str):
    assert _is_heading(line)


@pytest.mark.parametrize(
    "line",
    ["2.13 to 2.75 g/cm3", "The results show that Vp increases", "3. Vp, Vs and density", ""],
)
def test_not_a_heading(line: str):
    assert not _is_heading(line)


def test_split_sections_tracks_current_section():
    prose = "carried over\n2. Methods\nwe measured\n3. Results\nVp = 3.8"
    assert _split_sections(prose, "1. Introduction") == [
        ("1. Introduction", "carried over"),
        ("2. Methods", "we measured"),
        ("3. Results", "Vp = 3.8"),
    ]


# --- chunk.py: chunk_pages ------------------------------------------------------

def test_chunk_pages_prose_and_table_with_caption():
    page1 = _page("1. Introduction\nRocks are porous.\n3. Results\nTable 1: Sample properties", page=1)
    page2 = _page("| rock | vp |\n|---|---|\n| sandstone | 3.8 |\n| shale | 2.9 |\nAfter the table.", page=2)
    chunks = chunk_pages([page1, page2])

    by_id = {c.metadata["chunk_id"]: c for c in chunks}
    assert list(by_id) == ["doc:p1", "doc:p2", "doc:t1", "doc:p3"]

    intro = by_id["doc:p1"]
    assert intro.page_content == "[1. Introduction]\nRocks are porous."
    assert intro.metadata["type"] == "text" and intro.metadata["caption"] is None

    table = by_id["doc:t1"]
    assert table.metadata["type"] == "table"
    assert table.metadata["page"] == 2
    assert table.metadata["section"] == "3. Results"  # seção atravessa a quebra de página
    assert table.metadata["caption"] == "Table 1: Sample properties"
    assert table.page_content.startswith("Table 1: Sample properties\n| rock | vp |")

    after = by_id["doc:p3"]
    assert after.metadata["section"] == "3. Results" and after.metadata["page"] == 2


def test_chunk_pages_skips_empty_tables_and_defaults_to_front_matter():
    chunks = chunk_pages([_page("Title of the paper\n| | |\n|---|---|\n| x | |")])
    assert [c.metadata["type"] for c in chunks] == ["text"]
    assert chunks[0].metadata["section"] == "Front matter"


def test_chunk_pages_splits_long_prose_with_overlap():
    sentences = [f"Sentence number {i} about porosity and velocity." for i in range(80)]
    chunks = chunk_pages([_page("3. Results\n" + " ".join(sentences))])

    assert len(chunks) > 1
    assert all(c.page_content.startswith("[3. Results]\n") for c in chunks)
    bodies = [c.page_content.removeprefix("[3. Results]\n") for c in chunks]
    assert all(len(b) <= chunk_mod.PROSE_CHUNK_SIZE for b in bodies)
    # overlap: o começo de cada chunk repete o final do anterior
    assert all(b[:30] in prev for prev, b in zip(bodies, bodies[1:]))
    assert [c.metadata["start_index"] for c in chunks] == sorted(c.metadata["start_index"] for c in chunks)


def test_chunk_pages_splits_large_tables_into_numbered_chunks():
    rows = "\n".join(f"| s{i:04d} | {'9' * 40} |" for i in range(200))
    chunks = chunk_pages([_page(f"| sample | vp |\n|---|---|\n{rows}")])
    ids = [c.metadata["chunk_id"] for c in chunks]
    assert len(ids) > 1 and ids == [f"doc:t{i}" for i in range(1, len(ids) + 1)]


# --- embed.py: gravação e leitura ------------------------------------------------

def _load(path: Path) -> dict:
    with np.load(path) as data:
        return {k: data[k] for k in data.files}

def _chunks() -> list[Document]:
    return chunk_pages([_page("3. Results\nGassmann fluid substitution.\n| rock | vp |\n|---|---|\n| sandstone | 3.8 |")])


def test_embed_chunks_roundtrip(tmp_path: Path):
    chunks = _chunks()
    out = tmp_path / "emb" / "doc.npz"
    embed.embed_chunks(chunks, FakeEmbedder(), out)

    loaded = _load(out)
    assert loaded["chunk_ids"].tolist() == [c.metadata["chunk_id"] for c in chunks]
    assert loaded["dense"].shape == (len(chunks), 1024)
    assert str(loaded["model"]) == embed.MODEL_NAME
    expected = FakeEmbedder().encode([embed.embedding_text(c) for c in chunks])
    for key in ("sparse_indptr", "sparse_tokens", "sparse_weights"):
        assert loaded[key].tolist() == pytest.approx(expected[key].tolist())
    fp = embed.fingerprint([embed.embedding_text(c) for c in chunks])
    assert embed.is_up_to_date(out, fp)


def test_embed_chunks_with_no_chunks_does_not_call_the_model(tmp_path: Path):
    embedder = FakeEmbedder()
    out = tmp_path / "empty.npz"
    embed.embed_chunks([], embedder, out)
    assert embedder.calls == 0
    loaded = _load(out)
    assert loaded["chunk_ids"].size == 0 and loaded["dense"].shape == (0, 1024)
    assert loaded["sparse_indptr"].tolist() == [0] and loaded["sparse_tokens"].size == 0


# --- app.ingestion.pipeline -------------------------------------------------------

@pytest.fixture
def pdf_root(tmp_path: Path) -> Path:
    raw = tmp_path / "raw_pdfs"
    raw.mkdir()
    _write_pdf(raw / "paper.pdf", ["1. Introduction", "3. Results Vp = 3.8 km/s"])
    _write_pdf(raw / "other.pdf", ["Abstract\nWe measured porosity of carbonate samples."])
    return tmp_path


def test_ingest_writes_chunks_and_embeddings(pdf_root: Path):
    embedder = FakeEmbedder()
    seen: list[str] = []

    reports = pipeline.ingest(embedder, pdf_root, on_document=lambda r: seen.append(r.doc_id))

    assert [r.doc_id for r in reports] == seen == ["other", "paper"]
    paper = reports[1]
    assert paper.pages == 2 and paper.embedding == "embedded" and paper.chunks > 0
    records = pipeline.read_chunks(pdf_root / "parsed" / "paper.jsonl")
    assert len(records) == paper.chunks
    assert all(r.metadata["doc_id"] == "paper" for r in records)
    # O que foi gravado é exatamente o que a API carrega.
    loaded = ChunkManager.load(pdf_root)
    assert loaded.doc_ids == ["other", "paper"]

    # Sem mudanças: usa o cache e não chama o modelo; force re-embeda.
    calls = embedder.calls
    assert {r.embedding for r in pipeline.ingest(embedder, pdf_root)} == {"cached"}
    assert embedder.calls == calls
    assert {r.embedding for r in pipeline.ingest(embedder, pdf_root, force=True)} == {"embedded"}
    assert embedder.calls > calls


def test_chunk_documents_only_parses(pdf_root: Path):
    reports = pipeline.chunk_documents(pdf_root, doc_ids=["paper"])
    assert [(r.doc_id, r.embedding) for r in reports] == [("paper", "skipped")]
    assert (pdf_root / "parsed" / "paper.jsonl").exists()
    assert not (pdf_root / "parsed" / "other.jsonl").exists()
    assert not (pdf_root / "embeddings").exists()


def test_embed_documents_reads_parsed_chunks(pdf_root: Path):
    pipeline.chunk_documents(pdf_root)
    reports = pipeline.embed_documents(FakeEmbedder(), pdf_root, doc_ids=["paper"])
    assert [(r.doc_id, r.embedding, r.pages) for r in reports] == [("paper", "embedded", None)]
    assert ChunkManager.load(pdf_root).doc_ids == ["paper"]


def test_chunks_roundtrip_through_jsonl(tmp_path: Path):
    chunks = [Document(page_content="Vp ≈ 3,8 km/s", metadata={"chunk_id": "d:p0", "type": "text"})]
    path = tmp_path / "parsed" / "d.jsonl"
    pipeline.write_chunks(chunks, path)
    assert pipeline.read_chunks(path) == chunks


def test_missing_documents_raise(tmp_path: Path, pdf_root: Path):
    with pytest.raises(DocumentNotFoundError, match="nenhum documento"):
        pipeline.chunk_documents(tmp_path / "vazio")
    with pytest.raises(DocumentNotFoundError, match="nao-existe"):
        pipeline.chunk_documents(pdf_root, doc_ids=["paper", "nao-existe"])
    with pytest.raises(DocumentNotFoundError):
        pipeline.embed_documents(FakeEmbedder(), pdf_root)  # ainda sem parsed/
