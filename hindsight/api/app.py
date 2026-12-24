"""The API server: uvicorn hindsight.api.app:app."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated, Any

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Request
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
from hindsight.config import Config
from hindsight.explain.run import explain_move


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Load the config from .env, config/hindsight.json and the environment."""
    load_dotenv()
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
    )
    app.state.config = Config.load()
    yield


def get_config(request: Request) -> Config:
    return request.app.state.config


def get_explainer() -> ExplainFn:
    return explain_move


type ConfigDep = Annotated[Config, Depends(get_config)]
type ExplainerDep = Annotated[ExplainFn, Depends(get_explainer)]


class ExplainIn(BaseModel):
    ply: int


app = FastAPI(lifespan=lifespan)


@app.get("/api/games/{id}", response_model=Review)
def review(id: str, config: ConfigDep) -> Review:
    try:
        return load_review(config.games, id, config.player)
    except GameNotFoundError:
        raise HTTPException(404, f"no game {id}") from None
    except BrokenFileError as error:
        raise HTTPException(500, str(error)) from None


@app.post("/api/games/{id}/feedback", status_code=204)
def feedback(id: str, body: FeedbackIn, config: ConfigDep) -> None:
    try:
        append_feedback(game_folder(config.games, id), body)
    except GameNotFoundError:
        raise HTTPException(404, f"no game {id}") from None


@app.post("/api/games/{id}/explain", response_model=None)
def explain(
    id: str, body: ExplainIn, config: ConfigDep, explainer: ExplainerDep
) -> Any:
    try:
        folder = game_folder(config.games, id)
        explanation = explain_game_move(folder, id, body.ply, config, explainer)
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
