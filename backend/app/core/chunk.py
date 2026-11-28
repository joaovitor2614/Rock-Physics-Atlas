"""Chunks ingeridos em memória: texto, metadados e embeddings.

Lê o que app.ingestion.pipeline grava (endpoints de /api/ingestion):
    <data>/parsed/<doc>.jsonl      texto + metadados de cada chunk
    <data>/embeddings/<doc>.npz    vetores densos e pesos lexicais, mesma ordem

A pasta <data> é `data/` na raiz do repositório, ou RPA_DATA_DIR se definida
(no Docker ela é montada como volume em /app/data).

O corpus tem poucos milhares de chunks: tudo cabe em memória, e a busca é uma
multiplicação matriz-vetor (ver app.retrieval.search).
"""
from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

log = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[3]
DENSE_DIM = 1024


def data_dir() -> Path:
    return Path(os.environ.get("RPA_DATA_DIR") or ROOT / "data")


@dataclass
class ChunkManager:
    texts: list[str] = field(default_factory=list)
    metadata: list[dict[str, Any]] = field(default_factory=list)
    dense: np.ndarray = field(default_factory=lambda: np.zeros((0, DENSE_DIM), dtype=np.float32))
    # Pesos lexicais de todos os chunks em três arrays paralelos: o i-ésimo peso
    # é do token sparse_tokens[i] no chunk sparse_rows[i]. Assim a pontuação
    # esparsa é vetorizada com numpy, sem laço por chunk.
    sparse_rows: np.ndarray = field(default_factory=lambda: np.zeros(0, dtype=np.int64))
    sparse_tokens: np.ndarray = field(default_factory=lambda: np.zeros(0, dtype=np.int32))
    sparse_weights: np.ndarray = field(default_factory=lambda: np.zeros(0, dtype=np.float32))

    def __len__(self) -> int:
        return len(self.texts)

    @property
    def doc_ids(self) -> list[str]:
        return sorted({m["doc_id"] for m in self.metadata})

    @classmethod
    def load(cls, root: Path | None = None) -> ChunkManager:
        """Carrega todos os documentos de `root` (padrão: `data_dir()`).

        Documentos sem embeddings, ou com embeddings de um chunking anterior
        (chunk_ids diferentes), ficam de fora com um aviso: um vetor associado
        ao texto errado devolveria trechos sem relação com a pergunta.
        """
        root = root or data_dir()
        parsed_dir, emb_dir = root / "parsed", root / "embeddings"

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
                    log.warning("embeddings desatualizados para %s (rode POST /api/ingestion/embedding); documento ignorado", jsonl.name)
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
            log.warning("nenhum chunk carregado de %s", root)
            return cls()
        return cls(
            texts=texts,
            metadata=metas,
            dense=np.concatenate(dense),
            sparse_rows=np.concatenate(rows),
            sparse_tokens=np.concatenate(toks),
            sparse_weights=np.concatenate(ws),
        )
