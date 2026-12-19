"""Entry point for uvicorn --factory hindsight.api.main:app."""

import logging
import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI

from hindsight.api.app import create_app
from hindsight.explain.config import DEFAULT_PATH, Config
from hindsight.explain.run import explain_move


def app() -> FastAPI:
    """Build the app from .env, config/explain.json and the environment."""
    load_dotenv()
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
    )
    games = Path(os.environ.get("HINDSIGHT_GAMES", "data/games"))
    return create_app(games, Config.load(None, DEFAULT_PATH), explain_move)
