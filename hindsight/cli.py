"""Command line: python -m hindsight.cli PGN MOVE [--config PATH] [--out FILE]."""

import argparse
import asyncio
import logging
from pathlib import Path

from dotenv import load_dotenv

from hindsight.agent import make_agent
from hindsight.analysis.engine import Engine
from hindsight.analysis.game import Game
from hindsight.analysis.maia import Maia
from hindsight.config import Config, ConfigError
from hindsight.explain import ExplainFailedError, explain
from hindsight.traces import trace_file

log = logging.getLogger("hindsight.cli")


def main(argv: list[str] | None = None) -> int:
    """Run the CLI and return the exit code."""
    parser = argparse.ArgumentParser(
        prog="python -m hindsight.cli", description="Explain one move of a game."
    )
    parser.add_argument("pgn", help="PGN file")
    parser.add_argument(
        "move", help="7 = the Player's 7th move, 7. = White's 7th, 7... = Black's 7th"
    )
    parser.add_argument(
        "--config",
        help="JSON config file (else env HINDSIGHT_CONFIG, else config/hindsight.json)",
    )
    parser.add_argument(
        "--out",
        help="write the Explanation to this file, only when an attempt parses (else print it)",
    )
    args = parser.parse_args(argv)

    try:
        config = Config.load(args.config)
    except ConfigError as e:
        log.error("config: %s", e)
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
    with (
        Engine(config.engine) as engine,
        trace_file(config.traces, game, ply) as provider,
    ):
        try:
            agent = make_agent(config.llm, provider)
        except ValueError as e:
            log.error("%s", e)
            return 2
        try:
            explanation = asyncio.run(explain(agent, game, ply, engine, Maia()))
        except ExplainFailedError as e:
            log.warning(
                "no attempt parses; %s; errors:",
                "nothing written" if args.out else "nothing printed",
            )
            for error in e.errors:
                log.warning("  %s", error)
            return 1
    log.info("the explanation parses")
    text = explanation.model_dump_json(indent=2)
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text + "\n", encoding="utf-8")
        log.info("wrote %s", out)
    else:
        print(text)
    return 0


if __name__ == "__main__":
    load_dotenv()
    logging.basicConfig(level=logging.INFO)
    raise SystemExit(main())
