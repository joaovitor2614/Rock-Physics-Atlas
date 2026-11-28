import json
from collections.abc import Sequence
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.core.chunk import ChunkManager
from app.extraction.llm import LLMError
from app.main import create_app

# Vocabulário de brinquedo: token id -> palavra. O encoder falso dá a cada texto
# um vetor denso com 1 nas palavras presentes e pesos esparsos 1.0 por palavra.
VOCAB = {1: "gassmann", 2: "porosity", 3: "velocity", 4: "carbonate"}
DIM = 8


class FakeEncoder:
    def encode(self, texts: Sequence[str]) -> dict[str, np.ndarray]:
        dense = np.zeros((len(texts), DIM), dtype=np.float32)
        indptr, toks, ws = [0], [], []
        for i, t in enumerate(texts):
            words = t.lower().split()
            for tid, w in VOCAB.items():
                if w in words:
                    dense[i, tid] = 1.0
                    toks.append(tid)
                    ws.append(1.0)
            indptr.append(len(toks))
            n = np.linalg.norm(dense[i])
            dense[i] = dense[i] / n if n else dense[i]
            dense[i, 0] = 0.01  # nenhum vetor é zero: o ranking denso cobre tudo
        return {
            "dense": dense,
            "sparse_indptr": np.asarray(indptr, dtype=np.int64),
            "sparse_tokens": np.asarray(toks, dtype=np.int32),
            "sparse_weights": np.asarray(ws, dtype=np.float32),
        }


CHUNKS = {
    "docA": [
        ("gassmann fluid substitution", "text"),
        ("| sample | porosity | velocity |", "table"),
    ],
    "docB": [
        ("carbonate porosity", "text"),
        ("acknowledgements", "text"),
    ],
}


class FakeLLM:
    provider = "fake"
    model = "fake-1"

    def complete_json(self, system: str, user: str, schema: dict) -> str:
        return "{}"


@pytest.fixture
def data_root(tmp_path: Path) -> Path:
    parsed, emb = tmp_path / "parsed", tmp_path / "embeddings"
    parsed.mkdir()
    emb.mkdir()
    enc = FakeEncoder()
    for doc, chunks in CHUNKS.items():
        ids = [f"{doc}:p{i}" for i in range(len(chunks))]
        with (parsed / f"{doc}.jsonl").open("w", encoding="utf-8") as f:
            for cid, (text, kind) in zip(ids, chunks):
                meta = {"doc_id": doc, "source_file": f"{doc}.pdf", "page": 1, "type": kind,
                        "section": "Results", "caption": None, "chunk_id": cid}
                f.write(json.dumps({"text": text, "metadata": meta}) + "\n")
        arrays = enc.encode([t for t, _ in chunks])
        np.savez(emb / f"{doc}.npz", chunk_ids=np.asarray(ids), **arrays)
    return tmp_path


@pytest.fixture
def client(data_root: Path) -> TestClient:
    app = create_app(chunks=ChunkManager.load(data_root), encoder=FakeEncoder(), llm=FakeLLM())
    with TestClient(app) as c:
        yield c


def test_load_skips_docs_without_or_with_stale_embeddings(data_root: Path):
    parsed, emb = data_root / "parsed", data_root / "embeddings"
    (emb / "docB.npz").unlink()
    (parsed / "docC.jsonl").write_text(
        json.dumps({"text": "x", "metadata": {"doc_id": "docC", "chunk_id": "docC:p0"}}) + "\n"
    )
    np.savez(emb / "docC.npz", chunk_ids=np.asarray(["outro"]), **FakeEncoder().encode(["x"]))
    assert ChunkManager.load(data_root).doc_ids == ["docA"]


def test_health(client: TestClient):
    body = client.get("/api/health").json()
    assert body == {
        "status": "ok", "chunks": 4, "documents": ["docA", "docB"],
        "llm_provider": "fake", "llm_model": "fake-1",
    }


def test_search_returns_best_chunk_with_provenance(client: TestClient):
    body = client.post("/api/search", json={"query": "gassmann", "k": 2}).json()
    top = body["hits"][0]
    assert top["chunk_id"] == "docA:p0"
    assert top["doc_id"] == "docA" and top["page"] == 1 and top["rank"] == 1
    assert top["text"] == "gassmann fluid substitution"
    assert top["sparse_rank"] == 1 and top["sparse_score"] == pytest.approx(1.0)
    assert len(body["hits"]) == 2 and body["total_chunks"] == 4


def test_sparse_mode_drops_chunks_without_shared_tokens(client: TestClient):
    hits = client.post("/api/search", json={"query": "porosity", "mode": "sparse"}).json()["hits"]
    assert {h["chunk_id"] for h in hits} == {"docA:p1", "docB:p0"}


def test_filters(client: TestClient):
    hits = client.post("/api/search", json={"query": "porosity", "types": ["table"]}).json()["hits"]
    assert [h["chunk_id"] for h in hits] == ["docA:p1"]
    hits = client.post("/api/search", json={"query": "porosity", "doc_ids": ["docB"]}).json()["hits"]
    assert {h["doc_id"] for h in hits} == {"docB"}


def test_rejects_blank_query(client: TestClient):
    assert client.post("/api/search", json={"query": "   "}).status_code == 422
    assert client.post("/api/search", json={"query": "x", "k": 0}).status_code == 422


def test_data_dir_comes_from_env(data_root: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("RPA_DATA_DIR", str(data_root))
    assert len(ChunkManager.load()) == 4


# --- escolha do componente generativo no boot ----------------------------------

def test_boot_fails_with_anthropic_provider_and_no_key(data_root: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("RPA_LLM_PROVIDER", "anthropic")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    app = create_app(chunks=ChunkManager.load(data_root), encoder=FakeEncoder())
    with pytest.raises(LLMError, match="ANTHROPIC_API_KEY"):
        with TestClient(app):
            pass


def test_boot_with_anthropic_provider(data_root: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("RPA_LLM_PROVIDER", "anthropic")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-teste")
    monkeypatch.delenv("RPA_LLM_MODEL", raising=False)
    app = create_app(chunks=ChunkManager.load(data_root), encoder=FakeEncoder())
    with TestClient(app) as c:
        body = c.get("/api/health").json()
    assert (body["llm_provider"], body["llm_model"]) == ("anthropic", "claude-sonnet-5-5")


def test_boot_defaults_to_local_provider(data_root: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("RPA_LLM_PROVIDER", raising=False)
    monkeypatch.delenv("RPA_LLM_MODEL", raising=False)
    app = create_app(chunks=ChunkManager.load(data_root), encoder=FakeEncoder())
    with TestClient(app) as c:
        body = c.get("/api/health").json()
    assert (body["llm_provider"], body["llm_model"]) == ("local", "qwen3:14b")


def test_boot_fails_with_unknown_provider(data_root: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("RPA_LLM_PROVIDER", "openai")
    app = create_app(chunks=ChunkManager.load(data_root), encoder=FakeEncoder())
    with pytest.raises(LLMError, match="inválido"):
        with TestClient(app):
            pass
