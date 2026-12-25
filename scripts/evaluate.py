"""Explain a fixed list of moves with the current prompt, as one MLflow evaluation run.

Usage: uv run --group evaluation python -m scripts.evaluate NAME [--moves FILE] [--workers N] [--url URL]
"""

import argparse
import json
import logging
import os
import urllib.request
from collections.abc import Callable
from functools import partial
from http.client import HTTPException
from pathlib import Path
from typing import Any

import chess.engine
from dotenv import load_dotenv
from opentelemetry.sdk.trace import Span, SpanProcessor
from pydantic import BaseModel, ConfigDict, TypeAdapter
from pydantic_ai.models import Model

from hindsight.analysis.engine import Engine
from hindsight.analysis.game import Game
from hindsight.analysis.maia import Maia
from hindsight.api.review import (
    BrokenFileError,
    GameNotFoundError,
    game_folder,
    load_game,
    read_validated,
)
from hindsight.config import Config, ConfigError
from hindsight.explain import prompt
from hindsight.explain.run import explain_move
from hindsight.explain.setup import SetupError, chat_model, load_maia
from scripts.mlflow_convert import DEFAULT_URL, chat_messages

DEFAULT_MOVES = Path(__file__).resolve().parents[1] / "config" / "evaluation.json"
EXPERIMENT = "prompt-evaluation"

log = logging.getLogger("hindsight.evaluate")

Moves = list[tuple[Game, int]]


class Move(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    game: str
    ply: int


def read_moves(path: Path, games: Path, player: str | None) -> Moves:
    try:
        entries = read_validated(path, str(path), TypeAdapter(list[Move]))
        if not entries:
            raise SetupError(f"{path}: no moves")
        loaded: dict[str, Game] = {}
        moves: Moves = []
        seen: set[tuple[str, int]] = set()
        for entry in entries:
            if entry.game not in loaded:
                folder = game_folder(games, entry.game)
                loaded[entry.game], _ = load_game(folder, entry.game, player)
            game = loaded[entry.game]
            if not 0 <= entry.ply < len(game.moves):
                raise SetupError(f"{path}: game {game.id} has no ply {entry.ply}")
            if (game.id, entry.ply) in seen:
                raise SetupError(f"{path}: game {game.id} ply {entry.ply} twice")
            seen.add((game.id, entry.ply))
            moves.append((game, entry.ply))
    except GameNotFoundError as e:
        raise SetupError(f"no game file {games / str(e) / 'game.pgn'}") from None
    except BrokenFileError as e:
        raise SetupError(" ".join(str(e).split())) from None
    return moves


def check_server(url: str) -> None:
    try:
        with urllib.request.urlopen(f"{url}/health", timeout=10):
            pass
    except (OSError, ValueError, HTTPException) as e:
        raise SetupError(
            f"MLflow does not answer at {url} (start it with `just mlflow`): {e}"
        ) from None


def check_stockfish(path: str) -> None:
    try:
        chess.engine.SimpleEngine.popen_uci(path).quit()
    except (OSError, chess.engine.EngineError) as e:
        raise SetupError(f"cannot start stockfish {path!r}: {e}") from None


class ChatMessages(SpanProcessor):
    """Sets mlflow.chat.messages, which MLflow's UI needs to show a conversation."""

    def __init__(self) -> None:
        self._last: dict[int, list[dict[str, Any]]] = {}

    # the private hook: MLflow exports the span in on_end, so it is too late there
    def _on_ending(self, span: Span) -> None:
        attributes = span.attributes or {}
        trace = span.get_span_context().trace_id
        if "gen_ai.input.messages" in attributes:
            chat = self._last[trace] = chat_messages(
                json.loads(str(attributes["gen_ai.input.messages"]))
                + json.loads(str(attributes.get("gen_ai.output.messages", "[]")))
            )
        elif span.parent is None:
            chat = self._last.pop(trace, None)
        else:
            return
        if chat:
            span.set_attribute("mlflow.chat.messages", json.dumps(chat))


def evaluate(
    name: str,
    moves: Moves,
    moves_file: Path,
    config: Config,
    make_model: Callable[[], Model],
    engine: Engine,
    maia: Maia,
    tracking_uri: str,
    workers: int,
) -> tuple[str, int]:
    """Record the run; return the experiment id and the number of rows that parse."""
    os.environ.update(
        # else pydantic-ai's spans form a second trace
        MLFLOW_TRACE_PROPAGATE_TO_OTEL_CONTEXT="true",
        # else MLflow explains the first row twice
        MLFLOW_GENAI_EVAL_SKIP_TRACE_VALIDATION="true",
        MLFLOW_GENAI_EVAL_MAX_WORKERS=str(workers),
        MLFLOW_DISABLE_TELEMETRY="true",
        MLFLOW_DISABLE_AGENT_HINT="1",
    )
    import mlflow
    from mlflow.entities import Trace
    from mlflow.genai.scorers import scorer
    from mlflow.tracing.provider import get_bridged_tracer_provider

    mlflow.set_tracking_uri(tracking_uri)
    experiment = mlflow.set_experiment(EXPERIMENT)
    # evaluate() turns autolog on, which records each model and tool call a second time
    mlflow.autolog(disable=True)
    provider = get_bridged_tracer_provider()
    provider.add_span_processor(ChatMessages())
    games = {game.id: game for game, _ in moves}
    parsed: list[tuple[str, int]] = []

    @mlflow.trace(name="explanation")
    def predict(game: str, ply: int) -> dict:
        # MLflow's UI pairs the rows of two runs by session, and pydantic-ai gives each run a new one
        mlflow.update_current_trace(session_id=f"{game}:{ply}")
        # MLflow skips the scorers of a row that raises
        try:
            # not shared: a model's HTTP client is bound to one event loop, and each row has its own
            outcome = explain_move(
                games[game],
                ply,
                config.explain,
                make_model(),
                engine,
                maia,
                provider,
            )
        except Exception as e:
            log.exception("game %s ply %d failed", game, ply)
            return {"errors": [f"{type(e).__name__}: {e}"]}
        if outcome.explanation is None:
            return {"errors": outcome.errors}
        parsed.append((game, ply))
        return outcome.explanation.dump()

    @scorer
    def parses(outputs: dict) -> bool:
        return "errors" not in outputs

    @scorer
    def tool_calls(trace: Trace) -> int:
        return sum(
            span.get_attribute("gen_ai.operation.name") == "execute_tool"
            for span in trace.data.spans
        )

    @scorer
    def words(outputs: dict) -> int | None:
        # no value, so that a failed row neither looks short nor lowers the mean
        if "errors" in outputs:
            return None
        return sum(
            len(block["text"].split())
            for section in outputs["sections"]
            for block in section["blocks"]
            if block["type"] == "text"
        )

    with mlflow.start_run(run_name=name):
        mlflow.log_text(prompt.instructions(), "instructions.txt")
        mlflow.log_params(
            {
                "model": make_model().model_name,
                "depth": engine.depth,
                "attempts": config.explain.attempts,
                "moves": moves_file.name,
            }
        )
        mlflow.genai.evaluate(
            data=[{"inputs": {"game": g.id, "ply": ply}} for g, ply in moves],
            predict_fn=predict,
            scorers=[parses, tool_calls, words],
        )
    return experiment.experiment_id, len(parsed)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m scripts.evaluate",
        description="Explain a list of moves and record it as an MLflow evaluation run.",
    )
    parser.add_argument("name", help="name of the MLflow run")
    parser.add_argument("--moves", type=Path, default=DEFAULT_MOVES, help="move list")
    parser.add_argument("--workers", type=int, default=3, help="moves at a time")
    parser.add_argument("--url", default=DEFAULT_URL, help="MLflow server")
    args = parser.parse_args(argv)
    if args.workers < 1:
        parser.error("--workers must be at least 1")
    url = args.url.rstrip("/")

    try:
        config = Config.load()
        moves = read_moves(args.moves, config.games, config.player)
        check_server(url)
        chat_model(config.llm)
        check_stockfish(config.engine.stockfish)
        maia = load_maia()
    except ConfigError as e:
        log.error("config: %s", e)
        return 2
    except SetupError as e:
        log.error("%s", e)
        return 2

    with Engine(config.engine) as engine:
        experiment, parsed = evaluate(
            args.name,
            moves,
            args.moves,
            config,
            partial(chat_model, config.llm),
            engine,
            maia,
            url,
            args.workers,
        )
    print(f"{parsed} of {len(moves)} rows parsed")
    print(f"{url}/#/experiments/{experiment}")
    return 0


if __name__ == "__main__":
    load_dotenv()
    logging.basicConfig(level=logging.INFO)
    raise SystemExit(main())
