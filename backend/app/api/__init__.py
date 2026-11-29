"""Registro dos sub-routers da API (definidos em app/routers)."""
from fastapi import FastAPI

from app.routers import health, ingestion, query, search

ROUTERS = (health.router, search.router, query.router, ingestion.router)


def register_routers(app: FastAPI) -> None:
    for router in ROUTERS:
        app.include_router(router)
