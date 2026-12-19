from collections.abc import Callable
from pathlib import Path

from fastapi import FastAPI, HTTPException

from hindsight.api.feedback import FeedbackIn, append_feedback
from hindsight.api.review import (
    BrokenFileError,
    GameNotFoundError,
    Review,
    game_folder,
    load_review,
)
from hindsight.explain.config import Config
from hindsight.explain.game import Game
from hindsight.explain.run import Outcome

type ExplainFn = Callable[[Game, int, Config], Outcome]


def create_app(games: Path, config: Config, explain: ExplainFn) -> FastAPI:
    """Build the app over a games folder."""
    app = FastAPI()

    @app.get("/api/games/{id}", response_model=Review)
    def review(id: str) -> Review:
        try:
            return load_review(games, id, config.player)
        except GameNotFoundError:
            raise HTTPException(404, f"no game {id}") from None
        except BrokenFileError as error:
            raise HTTPException(500, str(error)) from None

    @app.post("/api/games/{id}/feedback", status_code=204)
    def feedback(id: str, body: FeedbackIn) -> None:
        try:
            append_feedback(game_folder(games, id), body)
        except GameNotFoundError:
            raise HTTPException(404, f"no game {id}") from None

    return app
