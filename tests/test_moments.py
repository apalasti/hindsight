import shutil
from pathlib import Path

import pytest

from hindsight.analysis.engine import Engine, EngineSettings
from hindsight.analysis.game import Game
from hindsight.analysis.maia import MODEL, Maia
from hindsight.moments import pick_moments

pytestmark = pytest.mark.skipif(
    shutil.which("stockfish") is None or not MODEL.exists(),
    reason="stockfish or models/maia3-23m.onnx is not on this machine",
)

FIXTURE = Path(__file__).parent / "fixtures" / "186802833334.pgn"


def test_picks_the_six_moments_of_the_sample_game(tmp_path: Path) -> None:
    game = Game.from_pgn(str(FIXTURE), player="palastiandras")
    # Plies 67 and 68 sit on the 15 and 10 point lines; only one thread gives the same drops every run.
    with Engine(
        EngineSettings(
            stockfish=shutil.which("stockfish") or "stockfish",
            depth=14,
            threads=1,
            cache=tmp_path / "cache.json",
        )
    ) as engine:
        moments = pick_moments(game, engine, Maia())

    assert moments == [
        {"ply": 13, "kind": "miss"},
        {"ply": 25, "kind": "blunder"},
        {"ply": 47, "kind": "tricky"},
        {"ply": 49, "kind": "miss"},
        {"ply": 67, "kind": "blunder"},
        {"ply": 69, "kind": "miss"},
    ]
