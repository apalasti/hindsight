"""Command line: python -m hindsight.explain PGN MOVE [--config PATH] [--out FILE]."""

import argparse
import json
import logging
from pathlib import Path

from dotenv import load_dotenv

from hindsight.analysis.game import Game
from hindsight.explain.config import DEFAULT_PATH, Config, ConfigError
from hindsight.explain.run import SetupError, explain_move, write_explanation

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
        help=f"JSON config file (else env HINDSIGHT_EXPLAIN_CONFIG, else {DEFAULT_PATH})",
    )
    parser.add_argument(
        "--out",
        help="write the Explanation to this file, only when the run passes (else print it)",
    )
    args = parser.parse_args(argv)

    try:
        config = Config.load(args.config, DEFAULT_PATH)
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
        outcome = explain_move(game, ply, config)
    except SetupError as e:
        log.error("%s", e)
        return 2

    if outcome.explanation is None:
        log.warning(
            "no attempt passes the check; %s (trace: %s); best attempt has %d errors:",
            "nothing written" if args.out else "nothing printed",
            outcome.trace,
            len(outcome.errors),
        )
        for error in outcome.errors:
            log.warning("  %s", error)
        return 1
    log.info("best attempt passes the check")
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
