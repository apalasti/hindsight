"""Command line: python -m hindsight.explain PGN MOVE [--config PATH]."""

import argparse
import asyncio
import json
import logging
import os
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
from hindsight.explain.config import Config, ConfigError
from hindsight.explain.engine import Engine
from hindsight.explain.game import Game
from hindsight.explain.parse import ExplainParser
from hindsight.explain.prompt import ExplainPrompter
from hindsight.explain.tools import tools

log = logging.getLogger("hindsight.explain")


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


def main(argv: list[str] | None = None) -> int:
    """Run the CLI and return the exit code."""
    parser = argparse.ArgumentParser(
        prog="python -m hindsight.explain", description="Explain one move of a game."
    )
    parser.add_argument("pgn", help="PGN file")
    parser.add_argument(
        "move", help="7 = the Player's 7th move, 7. = White's 7th, 7... = Black's 7th"
    )
    parser.add_argument(
        "--config", help="JSON config file (else env HINDSIGHT_EXPLAIN_CONFIG)"
    )
    args = parser.parse_args(argv)

    try:
        config = Config.load(args.config)
    except ConfigError as e:
        log.error("config: %s", e)
        return 2
    key = os.environ.get("OLLAMA_API_KEY")
    if not key:
        log.error("OLLAMA_API_KEY is not set")
        return 2
    try:
        game = Game.from_pgn(args.pgn, player=config.player)
        ply = game.ply_of(args.move, config.player)
        side = game.mover(ply)
    except (OSError, ValueError, IndexError) as e:
        log.error("input: %s", e)
        return 2
    log.info(
        "explaining %s (ply %d, %s move) of game %s",
        game.move_label(ply),
        ply,
        side,
        game.id,
    )
    try:
        engine = Engine(
            config.stockfish, config.depth, config.threads, config.engine_cache
        )
        engine.lines(game.board(ply), 1)
    except (OSError, ValueError, chess.engine.EngineError) as e:
        log.error("cannot start stockfish %r: %s", config.stockfish, e)
        return 2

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

    if explanation is None or errors:
        log.warning(
            "no attempt passes the check; nothing printed (trace: %s); best attempt has %d errors:",
            path,
            len(errors),
        )
        for error in errors:
            log.warning("  %s", error)
        return 1
    log.info("best attempt passes the check")
    print(json.dumps(explanation.dump(), indent=2))
    return 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    raise SystemExit(main())
