"""Dev script: pick the Moments of a game in data/games and explain each one.

Usage: uv run python -m scripts.fill_game [GAME_ID]   (default: the sample game)
"""

import json
import shutil
import subprocess
import sys
from pathlib import Path

from dotenv import load_dotenv

from hindsight.analysis.engine import Engine
from hindsight.analysis.game import Game
from hindsight.analysis.maia import Maia
from hindsight.explain.config import DEFAULT_PATH, Config
from hindsight.moments import pick_moments

SAMPLE = "186802833334"
SOURCE = Path("data/explain/games") / f"{SAMPLE}.pgn"


def main(game_id: str) -> int:
    folder = Path("data/games") / game_id
    config = Config.load(None, DEFAULT_PATH)
    if config.player is None:
        print(f"no player: set it in {DEFAULT_PATH}")
        return 2
    pgn = folder / "game.pgn"
    if not pgn.exists():
        if game_id != SAMPLE:
            print(f"no {pgn}: import the game first")
            return 2
        folder.mkdir(parents=True, exist_ok=True)
        shutil.copy(SOURCE, pgn)
    game = Game.from_pgn(str(pgn), config.player)

    with Engine(config.engine_settings()) as engine:
        moments = pick_moments(game, engine, Maia())

    explanations = folder / "explanations"
    explanations.mkdir(exist_ok=True)
    passed, failed = [], []
    for moment in moments:
        ply = moment["ply"]
        dots = "." if game.color(ply) == "white" else "..."
        text = f"{game.at(ply).fullmove_number}{dots}"
        run = subprocess.run(
            [
                sys.executable,
                "-m",
                "hindsight.explain",
                str(pgn),
                text,
                "--out",
                str(explanations / f"{ply}.json"),
            ],
            check=False,
        )
        (passed if run.returncode == 0 else failed).append((moment, run.returncode))

    out = folder / "moments.json"
    tmp = out.with_name(f"{out.name}.tmp")
    tmp.write_text(json.dumps(sorted((m for m, _ in passed), key=lambda m: m["ply"])))
    tmp.replace(out)

    for moment, code in failed:
        print(f"failed: ply {moment['ply']} {moment['kind']} (exit {code})")
    return 1 if failed else 0


if __name__ == "__main__":
    load_dotenv()
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else SAMPLE))
