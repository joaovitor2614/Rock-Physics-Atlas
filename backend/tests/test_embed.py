from pathlib import Path

import numpy as np
from langchain_core.documents import Document

from app.ingestion.embed import embedding_text, fingerprint, is_up_to_date


def test_prose_text_is_unchanged():
    doc = Document(page_content="[Results]\nVp = 3.8 km/s", metadata={"type": "text"})
    assert embedding_text(doc) == "[Results]\nVp = 3.8 km/s"


def test_table_gets_section_and_drops_separator_row():
    table = "Table 1: Samples\n| Rock | Vp |\n|---|:--:|\n| sandstone | 3.8 |"
    doc = Document(page_content=table, metadata={"type": "table", "section": "Results"})
    assert embedding_text(doc) == "[Results]\nTable 1: Samples\n| Rock | Vp |\n| sandstone | 3.8 |"


def test_fingerprint_changes_with_text_and_order():
    assert fingerprint(["a", "b"]) == fingerprint(["a", "b"])
    assert fingerprint(["a", "b"]) != fingerprint(["b", "a"])
    assert fingerprint(["ab"]) != fingerprint(["a", "b"])


def test_is_up_to_date(tmp_path: Path):
    path = tmp_path / "doc.npz"
    assert not is_up_to_date(path, "x")
    np.savez(path, fingerprint=np.asarray("x"))
    assert is_up_to_date(path, "x")
    assert not is_up_to_date(path, "y")
