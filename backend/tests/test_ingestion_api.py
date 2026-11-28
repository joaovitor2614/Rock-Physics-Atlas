"""Endpoints de /api/ingestion (PDFs gerados no teste, bge-m3 substituído).

O TestClient só devolve a resposta depois de rodar as BackgroundTasks, então
o job já terminou quando o POST retorna; o corpo do 202 ainda mostra "pending".
"""
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from test_ingestion import FakeEmbedder, _write_pdf


class FakeLLM:
    provider = "fake"
    model = "fake-1"

    def complete_json(self, system: str, user: str, schema: dict) -> str:
        return "{}"


class BrokenEmbedder(FakeEmbedder):
    def encode(self, texts):
        raise RuntimeError("sem memória")


@pytest.fixture
def root(tmp_path: Path) -> Path:
    raw = tmp_path / "raw_pdfs"
    raw.mkdir()
    _write_pdf(raw / "paper.pdf", ["1. Introduction Gassmann", "3. Results Vp = 3.8 km/s"])
    _write_pdf(raw / "other.pdf", ["2. Methods\nWe measured porosity and velocity of carbonate samples."])
    return tmp_path


def _client(root: Path, encoder=None) -> TestClient:
    app = create_app(encoder=encoder or FakeEmbedder(), llm=FakeLLM(), data_root=root)
    return TestClient(app)


@pytest.fixture
def client(root: Path):
    with _client(root) as c:
        yield c


def _health(c: TestClient) -> dict:
    return c.get("/api/health").json()


def test_full_ingestion_runs_in_background_and_reloads_search(client: TestClient):
    assert _health(client)["chunks"] == 0

    r = client.post("/api/ingestion", json={})
    assert r.status_code == 202
    job = r.json()
    assert job["kind"] == "ingestion" and job["status"] == "pending"

    done = client.get(f"/api/ingestion/jobs/{job['job_id']}").json()
    assert done["status"] == "succeeded" and done["error"] is None
    assert [(d["doc_id"], d["pages"], d["embedding"]) for d in done["documents"]] == [
        ("other", 1, "embedded"),
        ("paper", 2, "embedded"),
    ]
    assert done["started_at"] and done["finished_at"]

    health = _health(client)
    assert health["documents"] == ["other", "paper"]
    assert health["chunks"] == sum(d["chunks"] for d in done["documents"])
    hits = client.post("/api/search", json={"query": "Gassmann", "k": 1}).json()["hits"]
    assert len(hits) == 1


def test_chunking_is_synchronous_and_keeps_search_index(client: TestClient, root: Path):
    r = client.post("/api/ingestion/chunking", json={"doc_ids": ["paper"]})
    assert r.status_code == 200
    body = r.json()
    assert [d["doc_id"] for d in body["documents"]] == ["paper"]
    assert body["documents"][0]["embedding"] == "skipped"
    assert body["total_chunks"] == body["documents"][0]["chunks"] > 0
    assert (root / "parsed" / "paper.jsonl").exists()
    assert _health(client)["chunks"] == 0  # sem embeddings, nada muda na busca


def test_embedding_job_uses_parsed_chunks_and_cache(client: TestClient):
    client.post("/api/ingestion/chunking", json={})

    job = client.post("/api/ingestion/embedding", json={"doc_ids": ["paper"]}).json()
    done = client.get(f"/api/ingestion/jobs/{job['job_id']}").json()
    assert done["kind"] == "embedding" and done["status"] == "succeeded"
    assert [(d["doc_id"], d["embedding"], d["pages"]) for d in done["documents"]] == [("paper", "embedded", None)]
    assert _health(client)["documents"] == ["paper"]

    again = client.post("/api/ingestion/embedding", json={"doc_ids": ["paper"]}).json()
    assert client.get(f"/api/ingestion/jobs/{again['job_id']}").json()["documents"][0]["embedding"] == "cached"
    forced = client.post("/api/ingestion/embedding", json={"doc_ids": ["paper"], "force_embed": True}).json()
    assert client.get(f"/api/ingestion/jobs/{forced['job_id']}").json()["documents"][0]["embedding"] == "embedded"


@pytest.mark.parametrize("path", ["/api/ingestion", "/api/ingestion/chunking", "/api/ingestion/embedding"])
def test_unknown_document_is_404(client: TestClient, path: str):
    client.post("/api/ingestion/chunking", json={})  # para /embedding achar parsed/
    r = client.post(path, json={"doc_ids": ["paper", "nao-existe"]})
    assert r.status_code == 404 and "nao-existe" in r.json()["detail"]


def test_embedding_without_chunks_is_404(client: TestClient):
    assert client.post("/api/ingestion/embedding", json={}).status_code == 404


def test_unknown_job_is_404(client: TestClient):
    assert client.get("/api/ingestion/jobs/abc").status_code == 404


def test_empty_doc_ids_is_422(client: TestClient):
    assert client.post("/api/ingestion", json={"doc_ids": []}).status_code == 422


@pytest.mark.parametrize("path", ["/api/ingestion", "/api/ingestion/chunking", "/api/ingestion/embedding"])
def test_only_one_ingestion_at_a_time(client: TestClient, path: str):
    client.post("/api/ingestion/chunking", json={})
    with client.app.state.jobs.exclusive("outro-job"):
        r = client.post(path, json={})
    assert r.status_code == 409 and "outro-job" in r.json()["detail"]
    # Liberado o lock, volta a funcionar.
    assert client.post(path, json={}).status_code in (200, 202)


def test_failed_job_reports_error_and_releases_lock(root: Path):
    with _client(root, encoder=BrokenEmbedder()) as c:
        job = c.post("/api/ingestion", json={}).json()
        done = c.get(f"/api/ingestion/jobs/{job['job_id']}").json()
        assert done["status"] == "failed"
        assert done["error"] == "RuntimeError: sem memória"
        assert _health(c)["chunks"] == 0
        assert c.post("/api/ingestion/chunking", json={}).status_code == 200
