import inspect
import shutil
from pathlib import Path

import pytest

from hindsight.analysis.engine import Engine, EngineSettings
from hindsight.analysis.game import Game
from hindsight.explain import prompt
from hindsight.explain.tools import tools
from tests.configs import make_config

PGN = Path(__file__).resolve().parents[2] / "data/explain/games/186802833334.pgn"
PLY = 13
STOCKFISH = shutil.which("stockfish")
CONFIG = make_config()

pytestmark = pytest.mark.skipif(not PGN.exists(), reason="test game missing")


@pytest.fixture
def game() -> Game:
    return Game.from_pgn(str(PGN), player="palastiandras")


def test_names_and_signatures(game: Game, tmp_path: Path) -> None:
    with Engine(EngineSettings("stockfish", 8, 1, tmp_path / "c.json")) as engine:
        found = tools(game, engine, PLY, CONFIG)
    assert [t.__name__ for t in found] == ["engine_line", "board_facts"]
    for t in found:
        assert list(inspect.signature(t).parameters) == ["path"]
        assert t.__doc__


def test_board_facts(game: Game, tmp_path: Path) -> None:
    with Engine(EngineSettings("stockfish", 8, 1, tmp_path / "c.json")) as engine:
        board_facts = tools(game, engine, PLY, CONFIG)[1]
        text = board_facts(["b5"])
        start = board_facts([])
        bad = board_facts(["b5", "Qxh7"])
    assert "White to move" in text
    assert "Bc4: attacked by b5" in text
    assert "Black to move" in start
    assert bad.startswith("error:")
    assert "Qxh7" in bad
    assert "Legal moves" in bad


@pytest.mark.skipif(STOCKFISH is None, reason="stockfish missing")
def test_engine_line(
    game: Game, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(prompt, "TOP_LINES", 2)
    monkeypatch.setattr(prompt, "LINE_PLIES", 4)
    with Engine(EngineSettings(STOCKFISH, 8, 1, tmp_path / "c.json")) as engine:
        engine_line = tools(game, engine, PLY, CONFIG)[0]
        text = engine_line(["b5", "Bb3"])
        bad = engine_line(["e4"])
    assert "depth 8" in text
    assert (
        len([row for row in text.splitlines() if row.startswith("  ")])
        == prompt.TOP_LINES
    )
    sans = [
        [t for t in r.split()[1:] if not t[0].isdigit()] for r in text.splitlines()[1:]
    ]
    assert max(len(s) for s in sans) == prompt.LINE_PLIES
    assert "8..." in text
    assert bad.startswith("error:")
    assert "e4" in bad
