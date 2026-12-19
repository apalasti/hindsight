"""Explain one game move: the shared body of the CLI and the explain endpoint."""

import asyncio
import json
import logging
import os
import tempfile
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import chess.engine
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import ConsoleSpanExporter, SimpleSpanProcessor
from pydantic_ai.models import Model
from pydantic_ai.models.openai import OpenAIChatModel, OpenAIChatModelSettings
from pydantic_ai.providers.openai import OpenAIProvider
from pydantic_ai.usage import UsageLimits

from hindsight.explain import loop
from hindsight.explain.check import ExplainChecker
from hindsight.explain.config import Config
from hindsight.explain.contract import Explanation
from hindsight.explain.engine import Engine
from hindsight.explain.game import Game
from hindsight.explain.parse import ExplainParser
from hindsight.explain.prompt import ExplainPrompter
from hindsight.explain.tools import tools

log = logging.getLogger("hindsight.explain")


class SetupError(Exception):
    """The run cannot start: no API key, or Stockfish does not start."""


@dataclass(frozen=True)
class Outcome:
    explanation: Explanation | None
    errors: list[str]
    trace: Path

    @property
    def passed(self) -> bool:
        return self.explanation is not None and not self.errors


def make_model(config: Config, key: str) -> Model:
    """The chat model for the config, with its request settings."""
    settings = OpenAIChatModelSettings(
        openai_reasoning_effort=config.reasoning_effort,  # type: ignore[typeddict-item]
        max_tokens=config.max_tokens,
        timeout=config.timeout,
    )
    return OpenAIChatModel(
        config.model,
        provider=OpenAIProvider(base_url=config.base_url, api_key=key),
        settings=settings,
    )


def explain_move(game: Game, ply: int, config: Config) -> Outcome:
    """Run the explain loop for the game move at `ply`."""
    key = os.environ.get("OLLAMA_API_KEY")
    if not key:
        raise SetupError("OLLAMA_API_KEY is not set")
    try:
        engine = Engine(
            config.stockfish, config.depth, config.threads, config.engine_cache
        )
        engine.lines(game.board(ply), 1)
    except (OSError, ValueError, chess.engine.EngineError) as e:
        raise SetupError(f"cannot start stockfish {config.stockfish!r}: {e}") from e

    with engine:
        path = (
            Path(config.trace_dir)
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

        explanation, errors = asyncio.run(
            loop.run(
                make_model(config, key),
                ExplainPrompter(game, engine, ply, config),
                ExplainParser(game, ply, config),
                ExplainChecker(game, engine, ply, config),
                tools(game, engine, ply, config),
                config.attempts,
                provider,
                UsageLimits(tool_calls_limit=config.tool_calls_limit),
                labels={"game": game.id, "ply": ply},
            )
        )
        provider.shutdown()
        spans_file.close()
    return Outcome(explanation, errors, path)


def write_explanation(path: Path, explanation: Explanation) -> None:
    """Write the Explanation as JSON through a temp file and a rename."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        "w", dir=path.parent, prefix=f".{path.name}.", suffix=".tmp", delete=False
    ) as tmp:
        tmp_path = Path(tmp.name)
        try:
            tmp.write(json.dumps(explanation.dump(), indent=2) + "\n")
            tmp.flush()
            tmp.close()
            tmp_path.replace(path)
        except BaseException:
            tmp_path.unlink(missing_ok=True)
            raise
