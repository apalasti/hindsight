"""Dev script: pick the Moments of a game in data/games and explain each one.

Usage: uv run python -m scripts.fill_game [GAME_ID]   (default: the sample game)
"""

import asyncio
import json
import shutil
import sys
from pathlib import Path

from dotenv import load_dotenv
from opentelemetry.sdk.trace import TracerProvider

from hindsight.agent import make_agent
from hindsight.analysis.engine import Engine
from hindsight.analysis.game import Game
from hindsight.analysis.maia import Maia
from hindsight.api.explain import write_explanation
from hindsight.config import Config
from hindsight.explain import ExplainFailedError, explain
from hindsight.moments import pick_moments
from hindsight.traces import trace_file

SAMPLE = "186802833334"
SOURCE = Path("data/explain/games") / f"{SAMPLE}.pgn"


def main(game_id: str) -> int:
    config = Config.load()
    folder = config.games / game_id
    if config.player is None:
        print("no player: set it in config/hindsight.json or HINDSIGHT_PLAYER")
        return 2
    pgn = folder / "game.pgn"
    if not pgn.exists():
        if game_id != SAMPLE:
            print(f"no {pgn}: import the game first")
            return 2
        folder.mkdir(parents=True, exist_ok=True)
        shutil.copy(SOURCE, pgn)
    game = Game.from_pgn(str(pgn), config.player)

    try:
        make_agent(config.llm, TracerProvider())
    except ValueError as e:
        print(e)
        return 2

    maia = Maia()
    passed, failed = [], []
    with Engine(config.engine) as engine:
        for moment in pick_moments(game, engine, maia):
            ply = moment["ply"]
            print(f"explaining {game.move_label(ply)}")
            with trace_file(config.traces, game, ply) as provider:
                agent = make_agent(config.llm, provider)
                try:
                    explanation = asyncio.run(explain(agent, game, ply, engine, maia))
                except ExplainFailedError as e:
                    failed.append((moment, e))
                    continue
            write_explanation(folder / "explanations" / f"{ply}.json", explanation)
            passed.append(moment)

    out = folder / "moments.json"
    tmp = out.with_name(f"{out.name}.tmp")
    tmp.write_text(json.dumps(sorted(passed, key=lambda m: m["ply"])))
    tmp.replace(out)

    for moment, error in failed:
        print(f"failed: ply {moment['ply']} {moment['kind']} ({error})")
    return 1 if failed else 0


if __name__ == "__main__":
    load_dotenv()
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else SAMPLE))
