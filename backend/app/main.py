"""Ponto de entrada do uvicorn: `uvicorn app.main:app --app-dir backend`."""
import logging

from app.api.main import create_app

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

app = create_app()
