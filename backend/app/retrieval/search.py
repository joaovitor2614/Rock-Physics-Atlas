"""Busca híbrida (bge-m3 denso + esparso) sobre os chunks em memória.

Pontuações:
- denso: produto escalar entre vetores normalizados (= cosseno);
- esparso: soma de peso_query * peso_chunk nos tokens em comum (o "lexical
  matching" do bge-m3), que favorece termos exatos como "Gassmann";
- híbrido: Reciprocal Rank Fusion das duas listas. As escalas dos dois scores
  são diferentes (cosseno ~0.3-0.8, esparso ~0-0.3), e o RRF só usa a posição,
  então não exige calibrar pesos.

Os dados vêm de app.core.chunk.ChunkManager.
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Literal, Protocol

import numpy as np

from app.core.chunk import ChunkManager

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


def _sparse_scores(chunks: ChunkManager, q_tokens: np.ndarray, q_weights: np.ndarray) -> np.ndarray:
    scores = np.zeros(len(chunks), dtype=np.float32)
    if q_tokens.size == 0 or chunks.sparse_tokens.size == 0:
        return scores
    q = dict(zip(q_tokens.tolist(), q_weights.tolist()))
    mask = np.isin(chunks.sparse_tokens, q_tokens)
    hit_tokens = chunks.sparse_tokens[mask]
    contrib = chunks.sparse_weights[mask] * np.fromiter(
        (q[t] for t in hit_tokens.tolist()), dtype=np.float32, count=hit_tokens.size
    )
    np.add.at(scores, chunks.sparse_rows[mask], contrib)
    return scores


def search(
    chunks: ChunkManager,
    encoder: QueryEncoder,
    query: str,
    k: int = 8,
    mode: Mode = "hybrid",
    doc_ids: Sequence[str] | None = None,
    types: Sequence[str] | None = None,
) -> list[Hit]:
    if len(chunks) == 0:
        return []
    enc = encoder.encode([query])
    dense_scores = chunks.dense @ enc["dense"][0].astype(np.float32)
    indptr = enc["sparse_indptr"]
    sparse_scores = _sparse_scores(
        chunks,
        enc["sparse_tokens"][indptr[0] : indptr[1]],
        enc["sparse_weights"][indptr[0] : indptr[1]],
    )

    allowed = np.ones(len(chunks), dtype=bool)
    if doc_ids:
        wanted = set(doc_ids)
        allowed &= np.array([m["doc_id"] in wanted for m in chunks.metadata])
    if types:
        wanted = set(types)
        allowed &= np.array([m.get("type") in wanted for m in chunks.metadata])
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
            chunk_id=chunks.metadata[i]["chunk_id"],
            text=chunks.texts[i],
            metadata=chunks.metadata[i],
            score=fused[i],
            dense_score=float(dense_scores[i]),
            sparse_score=float(sparse_scores[i]),
            dense_rank=dense_rank.get(i),
            sparse_rank=sparse_rank.get(i),
        )
        for i in top
    ]
