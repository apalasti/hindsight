"""Entry point for uvicorn --factory hindsight.api.main:app."""

import logging

from dotenv import load_dotenv
from fastapi import FastAPI

from hindsight.api.app import create_app
from hindsight.config import Config
from hindsight.explain.run import explain_move


def app() -> FastAPI:
    """Build the app from .env, config/hindsight.json and the environment."""
    load_dotenv()
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
    )
    return create_app(Config.load(), explain_move)
