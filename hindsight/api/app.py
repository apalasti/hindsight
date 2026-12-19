from collections.abc import Callable
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from hindsight.api.feedback import FeedbackIn, append_feedback
from hindsight.api.review import (
    BrokenFileError,
    GameNotFoundError,
    Review,
    game_folder,
    load_game,
    load_review,
)
from hindsight.explain.config import Config
from hindsight.explain.game import Game
from hindsight.explain.run import Outcome, SetupError, write_explanation

type ExplainFn = Callable[[Game, int, Config], Outcome]


class ExplainIn(BaseModel):
    ply: int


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

    @app.post("/api/games/{id}/explain", response_model=None)
    def explain_move(id: str, body: ExplainIn) -> Any:
        try:
            folder = game_folder(games, id)
            game, _ = load_game(folder, id, config.player)
        except GameNotFoundError:
            raise HTTPException(404, f"no game {id}") from None
        except BrokenFileError as error:
            raise HTTPException(500, str(error)) from None
        sans = game.sans()
        ply = body.ply
        if ply not in range(len(sans)):
            raise HTTPException(422, f"ply {ply} is not a game move")
        try:
            outcome = explain(game, ply, config)
        except SetupError as error:
            raise HTTPException(500, str(error)) from None
        explanation = outcome.explanation
        if explanation is None:
            return JSONResponse(
                {"detail": "no attempt passed the check", "errors": outcome.errors},
                status_code=502,
            )
        for field, got, want in (
            ("game", explanation.game, id),
            ("ply", explanation.ply, ply),
            ("move", explanation.move, sans[ply]),
        ):
            if got != want:
                raise HTTPException(500, f"explanation {field} {got!r} is not {want!r}")
        write_explanation(folder / "explanations" / f"{ply}.json", explanation)
        return explanation.dump()

    return app
