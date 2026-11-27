"""Busca híbrida (bge-m3 denso + esparso) sobre os chunks já ingeridos.

Lê o que scripts/ingest.py gravou:
    data/parsed/<doc>.jsonl      texto + metadados de cada chunk
    data/embeddings/<doc>.npz    vetores densos e pesos lexicais, mesma ordem

Pontuações:
- denso: produto escalar entre vetores normalizados (= cosseno);
- esparso: soma de peso_query * peso_chunk nos tokens em comum (o "lexical
  matching" do bge-m3), que favorece termos exatos como "Gassmann";
- híbrido: Reciprocal Rank Fusion das duas listas. As escalas dos dois scores
  são diferentes (cosseno ~0.3-0.8, esparso ~0-0.3), e o RRF só usa a posição,
  então não exige calibrar pesos.

O índice inteiro fica em memória: o corpus tem poucos milhares de chunks, e uma
multiplicação matriz-vetor é mais rápida que qualquer banco vetorial nessa escala.
"""
from __future__ import annotations

import json
import logging
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal, Protocol

import numpy as np

log = logging.getLogger(__name__)

Mode = Literal["hybrid", "dense", "sparse"]
RRF_K = 60


class QueryEncoder(Protocol):
    """O que a busca precisa do embedder (ver app.ingestion.embed.Embedder)."""

    def encode(self, texts: Sequence[str]) -> dict[str, np.ndarray]: ...


@dataclass
class Hit:
    chunk_id: str
    text: str
    metadata: dict[str, Any]
    score: float
    dense_score: float
    sparse_score: float
    dense_rank: int | None
    sparse_rank: int | None


@dataclass
class ChunkIndex:
    texts: list[str] = field(default_factory=list)
    metadata: list[dict[str, Any]] = field(default_factory=list)
    dense: np.ndarray = field(default_factory=lambda: np.zeros((0, 1024), dtype=np.float32))
    # Pesos lexicais em CSR "achatado": para o i-ésimo peso, sparse_rows diz o chunk.
    sparse_rows: np.ndarray = field(default_factory=lambda: np.zeros(0, dtype=np.int64))
    sparse_tokens: np.ndarray = field(default_factory=lambda: np.zeros(0, dtype=np.int32))
    sparse_weights: np.ndarray = field(default_factory=lambda: np.zeros(0, dtype=np.float32))

    def __len__(self) -> int:
        return len(self.texts)

    @property
    def doc_ids(self) -> list[str]:
        return sorted({m["doc_id"] for m in self.metadata})

    @classmethod
    def load(cls, parsed_dir: Path, emb_dir: Path) -> ChunkIndex:
        texts: list[str] = []
        metas: list[dict[str, Any]] = []
        dense: list[np.ndarray] = []
        rows: list[np.ndarray] = []
        toks: list[np.ndarray] = []
        ws: list[np.ndarray] = []

        for jsonl in sorted(parsed_dir.glob("*.jsonl")):
            npz = emb_dir / f"{jsonl.stem}.npz"
            if not npz.exists():
                log.warning("sem embeddings para %s; documento ignorado", jsonl.name)
                continue
            with jsonl.open(encoding="utf-8") as f:
                chunks = [json.loads(line) for line in f if line.strip()]
            with np.load(npz) as data:
                ids = data["chunk_ids"].tolist()
                if ids != [c["metadata"]["chunk_id"] for c in chunks]:
                    # Chunking mudou depois do embedding: rode scripts/ingest.py.
                    log.warning("embeddings desatualizados para %s; documento ignorado", jsonl.name)
                    continue
                indptr = data["sparse_indptr"]
                offset = len(texts)
                dense.append(data["dense"].astype(np.float32))
                rows.append(np.repeat(np.arange(len(ids), dtype=np.int64) + offset, np.diff(indptr)))
                toks.append(data["sparse_tokens"].astype(np.int32))
                ws.append(data["sparse_weights"].astype(np.float32))
            texts.extend(c["text"] for c in chunks)
            metas.extend(c["metadata"] for c in chunks)

        if not texts:
            return cls()
        return cls(
            texts=texts,
            metadata=metas,
            dense=np.concatenate(dense),
            sparse_rows=np.concatenate(rows),
            sparse_tokens=np.concatenate(toks),
            sparse_weights=np.concatenate(ws),
        )

    def _sparse_scores(self, q_tokens: np.ndarray, q_weights: np.ndarray) -> np.ndarray:
        scores = np.zeros(len(self), dtype=np.float32)
        if q_tokens.size == 0 or self.sparse_tokens.size == 0:
            return scores
        q = dict(zip(q_tokens.tolist(), q_weights.tolist()))
        mask = np.isin(self.sparse_tokens, q_tokens)
        hit_tokens = self.sparse_tokens[mask]
        contrib = self.sparse_weights[mask] * np.fromiter(
            (q[t] for t in hit_tokens.tolist()), dtype=np.float32, count=hit_tokens.size
        )
        np.add.at(scores, self.sparse_rows[mask], contrib)
        return scores

    def search(
        self,
        encoder: QueryEncoder,
        query: str,
        k: int = 8,
        mode: Mode = "hybrid",
        doc_ids: Sequence[str] | None = None,
        types: Sequence[str] | None = None,
    ) -> list[Hit]:
        if len(self) == 0:
            return []
        enc = encoder.encode([query])
        dense_scores = self.dense @ enc["dense"][0].astype(np.float32)
        indptr = enc["sparse_indptr"]
        sparse_scores = self._sparse_scores(
            enc["sparse_tokens"][indptr[0] : indptr[1]],
            enc["sparse_weights"][indptr[0] : indptr[1]],
        )

        allowed = np.ones(len(self), dtype=bool)
        if doc_ids:
            wanted = set(doc_ids)
            allowed &= np.array([m["doc_id"] in wanted for m in self.metadata])
        if types:
            wanted = set(types)
            allowed &= np.array([m.get("type") in wanted for m in self.metadata])
        candidates = np.flatnonzero(allowed)
        if candidates.size == 0:
            return []

        def ranks(scores: np.ndarray, require_positive: bool) -> dict[int, int]:
            order = candidates[np.argsort(-scores[candidates], kind="stable")]
            if require_positive:
                # Sem nenhum token em comum o chunk não entra no ranking esparso.
                order = order[scores[order] > 0]
            return {int(i): r for r, i in enumerate(order, start=1)}

        dense_rank = ranks(dense_scores, require_positive=False)
        sparse_rank = ranks(sparse_scores, require_positive=True)

        if mode == "dense":
            fused = {i: float(dense_scores[i]) for i in dense_rank}
        elif mode == "sparse":
            fused = {i: float(sparse_scores[i]) for i in sparse_rank}
        else:
            fused = {
                i: 1 / (RRF_K + dense_rank[i]) + (1 / (RRF_K + sparse_rank[i]) if i in sparse_rank else 0.0)
                for i in dense_rank
            }

        top = sorted(fused, key=lambda i: fused[i], reverse=True)[:k]
        return [
            Hit(
                chunk_id=self.metadata[i]["chunk_id"],
                text=self.texts[i],
                metadata=self.metadata[i],
                score=fused[i],
                dense_score=float(dense_scores[i]),
                sparse_score=float(sparse_scores[i]),
                dense_rank=dense_rank.get(i),
                sparse_rank=sparse_rank.get(i),
            )
            for i in top
        ]
