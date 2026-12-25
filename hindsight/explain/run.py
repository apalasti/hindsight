"""Explain one game move: ask the model until an answer parses, and write its Explanation."""

import asyncio
import json
import logging
import os
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import chess.engine
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.trace import Status, StatusCode
from pydantic_ai.messages import ModelMessage
from pydantic_ai.models.instrumented import InstrumentationSettings, InstrumentedModel

from hindsight import llm
from hindsight.analysis.engine import Engine
from hindsight.analysis.game import Game
from hindsight.analysis.maia import Maia
from hindsight.explain import ExplainSettings, prompt, tools
from hindsight.explain.contract import By, Draft, Explanation
from hindsight.explain.parse import ParseError, parse
from hindsight.explain.setup import SetupError, chat_model
from hindsight.llm import LlmSettings

log = logging.getLogger("hindsight.explain")


@dataclass(frozen=True)
class Outcome:
    explanation: Explanation | None  # None unless an attempt parses
    errors: list[str]


def explain_move(
    game: Game,
    ply: int,
    settings: ExplainSettings,
    llm_settings: LlmSettings,
    engine: Engine,
    maia: Maia,
    provider: TracerProvider,
) -> Outcome:
    """Ask the model about the game move at `ply` until an answer parses."""
    model = chat_model(llm_settings)
    try:
        engine.lines(game.at(ply), 1)
    except (OSError, ValueError, chess.engine.EngineError) as e:
        raise SetupError(f"cannot start stockfish {engine.stockfish!r}: {e}") from e

    instrumented = InstrumentedModel(
        model,
        InstrumentationSettings(
            tracer_provider=provider, include_content=True, version=6
        ),
    )
    messages = [
        llm.system(prompt.instructions()),
        llm.user(prompt.task(game, ply)),
    ]
    explanation, errors = asyncio.run(
        explain(
            game,
            ply,
            settings,
            instrumented,
            messages,
            [
                tools.stockfish(game, ply, engine),
                tools.maia(game, ply, maia),
                tools.view_board(game, ply),
            ],
            engine.depth,
            provider,
        )
    )
    return Outcome(explanation, errors)


@dataclass(frozen=True)
class Attempts:
    history: list[ModelMessage]
    draft: Draft | None
    errors: list[str]
    model_error: Exception | None = None


def explanation_of(
    draft: Draft, game: Game, ply: int, model_name: str, depth: int
) -> Explanation:
    san = game.played(ply)
    return Explanation(
        id=f"{game.id}:{ply}:{san}",
        game=game.id,
        ply=ply,
        move=san,
        side=game.mover(ply),
        sections=draft.sections,
        by=By(model=model_name, engine="stockfish", depth=depth),
    )


async def explain(
    game: Game,
    ply: int,
    settings: ExplainSettings,
    model: InstrumentedModel,
    messages: list[ModelMessage],
    tools: list[Callable[..., Any]],
    depth: int,
    provider: TracerProvider,
) -> tuple[Explanation | None, list[str]]:
    """The conversation inside the `explain` span, then the Explanation from its Draft."""
    tracer = provider.get_tracer("hindsight.explain")
    attributes = {"game": game.id, "ply": ply, "model": model.model_name}
    with tracer.start_as_current_span("explain", attributes=attributes) as span:
        result = await attempts(
            model,
            messages,
            tools,
            settings.attempts,
            settings.max_tool_calls,
        )
        if result.model_error is not None:
            span.record_exception(result.model_error)
            span.set_status(Status(StatusCode.ERROR, str(result.model_error)))
    if result.draft is None:
        return None, result.errors
    return explanation_of(result.draft, game, ply, model.model_name, depth), []


async def attempts(
    model: InstrumentedModel,
    messages: list[ModelMessage],
    tools: list[Callable[..., Any]],
    attempts: int,
    max_tool_calls: int,
) -> Attempts:
    """Ask until an answer parses; the final history, the Draft if any, else the last errors."""
    errors: list[str] = []
    for n in range(1, attempts + 1):
        start = len(messages)
        try:
            messages = await llm.loop(
                model, messages, tools, max_tool_calls=max_tool_calls
            )
        except Exception as e:  # noqa: BLE001
            return Attempts(
                messages, None, [f"model: {type(e).__name__}: {e}"], model_error=e
            )
        used = llm.usage(messages[start:])
        try:
            draft = parse(llm.text(messages))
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
        return Attempts(messages, draft, [])
    return Attempts(messages, None, errors)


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
