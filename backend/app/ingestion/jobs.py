"""Jobs de ingestão em background, guardados em memória.

Só uma operação de escrita em <data> roda por vez (job de ingestão/embedding
ou chunking síncrono): duas ao mesmo tempo poderiam gravar um .jsonl enquanto
outra embeda a versão anterior dele. Os jobs se perdem quando o backend reinicia;
os arquivos gravados ficam.
"""
from __future__ import annotations

import logging
import threading
import uuid
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Literal

from app.ingestion.pipeline import DocumentReport, OnDocument

log = logging.getLogger(__name__)

JobKind = Literal["ingestion", "embedding"]
JobStatus = Literal["pending", "running", "succeeded", "failed"]


class IngestionBusyError(RuntimeError):
    def __init__(self, owner: str) -> None:
        super().__init__(f"já existe uma ingestão em andamento ({owner})")
        self.owner = owner


def _now() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class Job:
    kind: JobKind
    doc_ids: list[str] | None
    force_embed: bool
    job_id: str = field(default_factory=lambda: uuid.uuid4().hex)
    status: JobStatus = "pending"
    created_at: datetime = field(default_factory=_now)
    started_at: datetime | None = None
    finished_at: datetime | None = None
    error: str | None = None
    documents: list[DocumentReport] = field(default_factory=list)


class JobManager:
    def __init__(self) -> None:
        self._jobs: dict[str, Job] = {}
        self._lock = threading.Lock()
        self._owner: str | None = None  # job_id ativo, ou "chunking"

    def _acquire(self, owner: str) -> None:
        with self._lock:
            if self._owner is not None:
                raise IngestionBusyError(self._owner)
            self._owner = owner

    def _release(self, owner: str) -> None:
        with self._lock:
            if self._owner == owner:
                self._owner = None

    @contextmanager
    def exclusive(self, owner: str) -> Iterator[None]:
        """Para operações síncronas (chunking) que também escrevem em <data>."""
        self._acquire(owner)
        try:
            yield
        finally:
            self._release(owner)

    def create(self, kind: JobKind, doc_ids: Sequence[str] | None, force_embed: bool) -> Job:
        """Reserva a vez já na requisição, antes de responder 202."""
        job = Job(kind=kind, doc_ids=list(doc_ids) if doc_ids is not None else None, force_embed=force_embed)
        self._acquire(job.job_id)
        self._jobs[job.job_id] = job
        return job

    def get(self, job_id: str) -> Job | None:
        return self._jobs.get(job_id)

    def run(
        self,
        job: Job,
        work: Callable[[OnDocument], list[DocumentReport]],
        on_success: Callable[[], None],
    ) -> None:
        """Executa `work` (roda numa thread do threadpool, fora do event loop)."""
        job.status, job.started_at = "running", _now()
        try:
            work(job.documents.append)
            on_success()
            job.status = "succeeded"
        except Exception as e:  # o erro vai para o job; não há quem o receba
            log.exception("job %s (%s) falhou", job.job_id, job.kind)
            job.status, job.error = "failed", f"{type(e).__name__}: {e}"
        finally:
            job.finished_at = _now()
            self._release(job.job_id)
