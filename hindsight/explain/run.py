"""Explain one game move: ask the model until an answer parses, and write its Explanation."""

import asyncio
import json
import logging
import os
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import chess.engine
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import ConsoleSpanExporter, SimpleSpanProcessor
from opentelemetry.trace import Status, StatusCode
from pydantic_ai.messages import ModelMessage
from pydantic_ai.models.instrumented import InstrumentationSettings, InstrumentedModel

from hindsight import llm
from hindsight.analysis.engine import Engine
from hindsight.analysis.game import Game
from hindsight.analysis.maia import MODEL, Maia
from hindsight.config import Config
from hindsight.explain import prompt, tools
from hindsight.explain.contract import Explanation
from hindsight.explain.parse import ParseError, parse
from hindsight.llm import make_model

log = logging.getLogger("hindsight.explain")


class SetupError(Exception):
    """The run cannot start: no API key, Stockfish does not start, or the Maia model does not load."""


@dataclass(frozen=True)
class Outcome:
    explanation: Explanation | None  # None unless an attempt parses
    errors: list[str]
    trace: Path


def explain_move(game: Game, ply: int, config: Config) -> Outcome:
    """Ask the model about the game move at `ply` until an answer parses."""
    key = os.environ.get("OLLAMA_API_KEY")
    if not key:
        raise SetupError("OLLAMA_API_KEY is not set")
    try:
        engine = Engine(config.engine)
        engine.lines(game.at(ply), 1)
    except (OSError, ValueError, chess.engine.EngineError) as e:
        raise SetupError(
            f"cannot start stockfish {config.engine.stockfish!r}: {e}"
        ) from e

    with engine:
        try:
            human = Maia()
        except Exception as e:  # onnxruntime raises its own types (NoSuchFile derives from Exception, not OSError)
            raise SetupError(f"cannot load the Maia model {MODEL}: {e}") from e
        path = (
            config.explain.trace_dir
            / game.id
            / str(ply)
            / f"{datetime.now(UTC):%Y%m%dT%H%M%SZ}.jsonl"
        )
        path.parent.mkdir(parents=True, exist_ok=True)
        spans_file = path.open("a")
        provider = TracerProvider()
        provider.add_span_processor(
            SimpleSpanProcessor(
                ConsoleSpanExporter(
                    out=spans_file,
                    formatter=lambda span: span.to_json(indent=None) + "\n",
                )
            )
        )
        log.info("trace: %s", path)

        model = InstrumentedModel(
            make_model(config.llm, key),
            InstrumentationSettings(
                tracer_provider=provider, include_content=True, version=6
            ),
        )
        messages = [
            llm.system(prompt.instructions()),
            llm.user(prompt.task_text(game, engine, ply, config)),
        ]
        try:
            explanation, errors = asyncio.run(
                attempts(
                    game,
                    ply,
                    config,
                    model,
                    messages,
                    [
                        tools.stockfish(game, ply, engine),
                        tools.maia(game, ply, human),
                        tools.view_board(game, ply),
                    ],
                    provider,
                )
            )
        finally:
            provider.shutdown()
            spans_file.close()
    return Outcome(explanation, errors, path)


async def attempts(
    game: Game,
    ply: int,
    config: Config,
    model: InstrumentedModel,
    messages: list[ModelMessage],
    found: list[Callable[..., Any]],
    provider: TracerProvider,
) -> tuple[Explanation | None, list[str]]:
    """The first parsed explanation, else the last attempt's errors."""
    tracer = provider.get_tracer("hindsight.explain")
    attributes = {"game": game.id, "ply": ply, "model": config.llm.model}
    with tracer.start_as_current_span("explain", attributes=attributes) as span:
        errors: list[str] = []
        for n in range(1, config.explain.attempts + 1):
            start = len(messages)
            try:
                messages = await llm.loop(
                    model, messages, found, max_tool_calls=config.explain.max_tool_calls
                )
            except Exception as e:  # noqa: BLE001
                span.record_exception(e)
                span.set_status(Status(StatusCode.ERROR, str(e)))
                return None, [f"model: {type(e).__name__}: {e}"]
            used = llm.usage(messages[start:])
            try:
                explanation = parse(llm.text(messages), game, ply, config)
            except ParseError as e:
                errors = e.errors
                log.info(
                    "attempt %d: %d parse errors, %d tool calls, %d output tokens",
                    n,
                    len(errors),
                    used.tool_calls,
                    used.output_tokens,
                )
                messages = [*messages, llm.user(prompt.retry_message(errors))]
                continue
            log.info(
                "attempt %d parses, %d tool calls, %d output tokens",
                n,
                used.tool_calls,
                used.output_tokens,
            )
            return explanation, []
    return None, errors


def write_explanation(path: Path, explanation: Explanation) -> None:
    """Write the Explanation as JSON through a temp file and a rename."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    tmp_path = Path(name)
    try:
        with os.fdopen(fd, "w") as tmp:
            tmp.write(json.dumps(explanation.dump(), indent=2) + "\n")
        tmp_path.replace(path)
    except BaseException:
        tmp_path.unlink(missing_ok=True)
        raise
