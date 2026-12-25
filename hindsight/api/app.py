"""The API server: uvicorn hindsight.api.app:app."""

import logging
import threading
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from functools import cache
from typing import Annotated, Any

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from pydantic_ai.models import Model

from hindsight.analysis.engine import Engine
from hindsight.analysis.game import Game
from hindsight.analysis.maia import Maia
from hindsight.api.explain import (
    ExplainFailedError,
    ExplainFn,
    NotAGameMoveError,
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
from hindsight.explain.run import Outcome, explain_move
from hindsight.explain.setup import SetupError, chat_model, load_maia, trace_file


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


type ConfigDep = Annotated[Config, Depends(get_config)]


def get_model(config: ConfigDep) -> Model:
    return chat_model(config.llm)


def get_engine(config: ConfigDep) -> Iterator[Engine]:
    with Engine(config.engine) as engine:
        yield engine


# cache keeps no exception, so a failed load is tried again
@cache
def _cached_maia() -> Maia:
    return load_maia()


_maia_lock = threading.Lock()


def get_maia() -> Maia:
    with _maia_lock:
        return _cached_maia()


type ModelDep = Annotated[Model, Depends(get_model)]
type EngineDep = Annotated[Engine, Depends(get_engine)]
type MaiaDep = Annotated[Maia, Depends(get_maia)]


def get_explainer(
    config: ConfigDep, model: ModelDep, engine: EngineDep, maia: MaiaDep
) -> ExplainFn:
    def explain(game: Game, ply: int) -> Outcome:
        with trace_file(config.traces, game, ply) as provider:
            return explain_move(
                game, ply, config.explain, model, engine, maia, provider
            )

    return explain


type ExplainerDep = Annotated[ExplainFn, Depends(get_explainer)]


class ExplainIn(BaseModel):
    ply: int


app = FastAPI(lifespan=lifespan)


@app.exception_handler(SetupError)
def setup_failed(_: Request, error: SetupError) -> JSONResponse:
    return JSONResponse({"detail": str(error)}, status_code=500)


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
        explanation = explain_game_move(folder, id, body.ply, config.player, explainer)
    except GameNotFoundError:
        raise HTTPException(404, f"no game {id}") from None
    except NotAGameMoveError as error:
        raise HTTPException(422, str(error)) from None
    except BrokenFileError as error:
        raise HTTPException(500, str(error)) from None
    except MismatchError as error:
        raise HTTPException(500, f"explanation {error}") from None
    except ExplainFailedError as error:
        return JSONResponse(
            {"detail": str(error), "errors": error.errors}, status_code=502
        )
    return explanation.dump()
