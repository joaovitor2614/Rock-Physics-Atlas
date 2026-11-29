"""Erros da ingestão (ver app.ingestion.pipeline e app.ingestion.jobs)."""


class DocumentNotFoundError(LookupError):
    """Algum documento pedido não existe (ou não há nenhum para processar)."""


class IngestionBusyError(RuntimeError):
    """Já existe uma operação de escrita em <data> em andamento."""

    def __init__(self, owner: str) -> None:
        super().__init__(f"já existe uma ingestão em andamento ({owner})")
        self.owner = owner
