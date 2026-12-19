"""Entry point for uvicorn --factory hindsight.api.main:app."""

import os
from pathlib import Path

from fastapi import FastAPI

from hindsight.api.app import create_app
from hindsight.explain.config import Config
from hindsight.explain.run import explain_move


def app() -> FastAPI:
    """Build the app from the environment."""
    games = Path(os.environ.get("HINDSIGHT_GAMES", "data/games"))
    return create_app(games, Config.load(None), explain_move)
