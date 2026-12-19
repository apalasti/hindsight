from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from hindsight.api.explain import (
    ExplainFailedError,
    ExplainFn,
    NotAGameMoveError,
    SetupError,
    explain_game_move,
)
from hindsight.api.feedback import FeedbackIn, append_feedback
from hindsight.api.review import (
    BrokenFileError,
    GameNotFoundError,
    MismatchError,
    Review,
    game_folder,
    load_review,
)
from hindsight.explain.config import Config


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
            explanation = explain_game_move(folder, id, body.ply, config, explain)
        except GameNotFoundError:
            raise HTTPException(404, f"no game {id}") from None
        except NotAGameMoveError as error:
            raise HTTPException(422, str(error)) from None
        except (BrokenFileError, SetupError) as error:
            raise HTTPException(500, str(error)) from None
        except MismatchError as error:
            raise HTTPException(500, f"explanation {error}") from None
        except ExplainFailedError as error:
            return JSONResponse(
                {"detail": str(error), "errors": error.errors}, status_code=502
            )
        return explanation.dump()

    return app
