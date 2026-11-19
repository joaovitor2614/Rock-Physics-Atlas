"""Embeddings dos chunks com BAAI/bge-m3 (denso + esparso).

- Denso (1024 dims, normalizado): busca semântica por similaridade de cosseno.
- Esparso (peso por token): casamento lexical, cobre termos exatos como
  "Gassmann" ou "Hertz-Mindlin" na busca híbrida.

Saída por documento: data/embeddings/<doc>.npz com
    chunk_ids       (N,)        ids na mesma ordem do data/parsed/<doc>.jsonl
    dense           (N, 1024)   float32, normalizado (produto escalar = cosseno)
    sparse_indptr   (N+1,)      matriz esparsa em formato CSR:
    sparse_tokens   (nnz,)      ids de token do tokenizer do bge-m3
    sparse_weights  (nnz,)      pesos lexicais
    model, fingerprint          para invalidar o cache quando algo muda

O fingerprint cobre modelo, max_length e os textos embedados: se o chunking não
mudou, o documento não é re-embedado (ver `is_up_to_date`).
"""
from __future__ import annotations

import hashlib
import re
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np
from langchain_core.documents import Document

MODEL_NAME = "BAAI/bge-m3"
# Chunks de prosa têm ~1200 caracteres (~300-400 tokens); tabelas até ~3000
# caracteres, mas números viram muitos tokens. 2048 cobre ambos sem truncar.
MAX_LENGTH = 2048
BATCH_SIZE = 16

_SEPARATOR_ROW = re.compile(r"^\s*\|[\s:\-|]+\|\s*$", re.MULTILINE)


def embedding_text(chunk: Document) -> str:
    """Texto enviado ao modelo. O texto completo do chunk continua no JSONL.

    Prosa já vem com o prefixo "[seção]" do chunk.py. Tabelas recebem o mesmo
    prefixo e perdem as linhas separadoras do markdown (|---|---|), que só
    adicionam tokens sem significado; legenda e linhas com valores ficam, pois
    litologia e números importam para o casamento lexical.
    """
    if chunk.metadata.get("type") != "table":
        return chunk.page_content
    section = chunk.metadata.get("section") or ""
    body = _SEPARATOR_ROW.sub("", chunk.page_content)
    body = re.sub(r"\n{2,}", "\n", body).strip()
    return f"[{section}]\n{body}" if section else body


def fingerprint(texts: Sequence[str]) -> str:
    h = hashlib.sha256(f"{MODEL_NAME}|{MAX_LENGTH}".encode())
    for t in texts:
        h.update(b"\x00")
        h.update(t.encode("utf-8"))
    return h.hexdigest()


def is_up_to_date(path: Path, fp: str) -> bool:
    if not path.exists():
        return False
    try:
        with np.load(path) as data:
            return str(data["fingerprint"]) == fp
    except (OSError, KeyError, ValueError):
        return False


class Embedder:
    """Carrega o bge-m3 uma única vez e embeda listas de textos."""

    def __init__(self, model_name: str = MODEL_NAME, batch_size: int = BATCH_SIZE) -> None:
        try:
            import torch
            from FlagEmbedding import BGEM3FlagModel
        except ImportError as e:  # extra "retrieval" não instalado
            raise ImportError(
                "Dependências de embedding ausentes. Rode: uv sync --extra retrieval"
            ) from e

        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.batch_size = batch_size
        # fp16 só faz sentido em GPU; em CPU é mais lento e menos preciso.
        self.model = BGEM3FlagModel(
            model_name, use_fp16=self.device == "cuda", devices=self.device
        )

    def encode(self, texts: Sequence[str]) -> dict[str, np.ndarray]:
        out = self.model.encode(
            list(texts),
            batch_size=self.batch_size,
            max_length=MAX_LENGTH,
            return_dense=True,
            return_sparse=True,
            return_colbert_vecs=False,
        )
        dense = np.asarray(out["dense_vecs"], dtype=np.float32)
        indptr, tokens, weights = [0], [], []
        for lw in out["lexical_weights"]:
            for tok, w in lw.items():
                tokens.append(int(tok))
                weights.append(float(w))
            indptr.append(len(tokens))
        return {
            "dense": dense,
            "sparse_indptr": np.asarray(indptr, dtype=np.int64),
            "sparse_tokens": np.asarray(tokens, dtype=np.int32),
            "sparse_weights": np.asarray(weights, dtype=np.float32),
        }


def embed_chunks(chunks: Sequence[Document], embedder: Embedder, out_path: Path) -> None:
    texts = [embedding_text(c) for c in chunks]
    arrays = embedder.encode(texts) if texts else {
        "dense": np.zeros((0, 1024), dtype=np.float32),
        "sparse_indptr": np.zeros(1, dtype=np.int64),
        "sparse_tokens": np.zeros(0, dtype=np.int32),
        "sparse_weights": np.zeros(0, dtype=np.float32),
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    np.savez(
        out_path,
        chunk_ids=np.asarray([c.metadata["chunk_id"] for c in chunks], dtype=str),
        model=np.asarray(MODEL_NAME),
        fingerprint=np.asarray(fingerprint(texts)),
        **arrays,
    )


def load_embeddings(path: Path) -> dict[str, Any]:
    """Lê um .npz; `sparse` vira lista de dicts {token_id: peso} por chunk."""
    with np.load(path) as data:
        indptr, toks, ws = data["sparse_indptr"], data["sparse_tokens"], data["sparse_weights"]
        sparse = [
            dict(zip(toks[a:b].tolist(), ws[a:b].tolist()))
            for a, b in zip(indptr[:-1], indptr[1:])
        ]
        return {
            "chunk_ids": data["chunk_ids"].tolist(),
            "dense": data["dense"],
            "sparse": sparse,
            "model": str(data["model"]),
        }
