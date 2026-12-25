"""Command line: python -m hindsight.explain PGN MOVE [--config PATH] [--out FILE]."""

import argparse
import json
import logging
from pathlib import Path

from dotenv import load_dotenv

from hindsight.analysis.engine import Engine
from hindsight.analysis.game import Game
from hindsight.config import Config, ConfigError
from hindsight.explain.run import explain_move, write_explanation
from hindsight.explain.setup import SetupError, chat_model, load_maia, trace_file

log = logging.getLogger("hindsight.explain")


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
    try:
        model = chat_model(config.llm)
        with Engine(config.engine) as engine:
            maia = load_maia()
            with trace_file(config.traces, game, ply) as provider:
                outcome = explain_move(
                    game, ply, config.explain, model, engine, maia, provider
                )
    except SetupError as e:
        log.error("%s", e)
        return 2

    if outcome.explanation is None:
        log.warning(
            "no attempt parses; %s; errors:",
            "nothing written" if args.out else "nothing printed",
        )
        for error in outcome.errors:
            log.warning("  %s", error)
        return 1
    log.info("the explanation parses")
    if args.out:
        write_explanation(Path(args.out), outcome.explanation)
        log.info("wrote %s", args.out)
    else:
        print(json.dumps(outcome.explanation.dump(), indent=2))
    return 0


if __name__ == "__main__":
    load_dotenv()
    logging.basicConfig(level=logging.INFO)
    raise SystemExit(main())
