import asyncio
import shutil
from pathlib import Path

import pytest

from hindsight.analysis.engine import Engine, EngineSettings
from hindsight.analysis.game import Game, San
from hindsight.explain import prompt
from hindsight.explain.config import Config
from hindsight.explain.facts import facts

PGN = Path(__file__).resolve().parents[2] / "data/explain/games/186802833334.pgn"
STOCKFISH = shutil.which("stockfish")
CONFIG = Config(player="palastiandras", depth=8)

pytestmark = pytest.mark.skipif(not PGN.exists(), reason="test game missing")
needs_stockfish = pytest.mark.skipif(STOCKFISH is None, reason="stockfish missing")


@pytest.fixture(scope="module")
def game() -> Game:
    return Game.from_pgn(str(PGN), player="palastiandras")


@pytest.fixture
def engine(tmp_path: Path):
    with Engine(
        EngineSettings(STOCKFISH or "stockfish", 8, 1, tmp_path / "cache.json")
    ) as e:
        yield e


def test_system_teaches_the_output_shape() -> None:
    text = asyncio.run(prompt.ExplainPrompter(None, None, 0, CONFIG).system())
    assert '{"sections": [Section, ...]}' in text
    assert "top 3 lines" in text
    assert "claims" not in text.lower()
    assert "engine_line" in text
    assert "board_facts" in text
    assert "had Black" not in text
    for word in ("template", "kind", "keys", "show", "review page"):
        assert word not in text
    assert "The reader is the Player: a club player, about 1500 rapid." in text
    assert '"eyes"' not in text
    assert "[label](sq:e4)" in text
    assert "never a bare" not in text
    assert "tolerance" not in text


def test_system_uses_the_configured_audience() -> None:
    config = Config(audience="a beginner who knows how the pieces move")
    text = asyncio.run(prompt.ExplainPrompter(None, None, 0, config).system())
    assert "The reader is the Player: a beginner who knows how the pieces move." in text
    assert "1500" not in text


def test_render_facts(game: Game) -> None:
    text = prompt.render_facts(facts(game.at(14)))
    assert "White to move" in text
    assert "white Bc4: attacked by b5; defended by d3" in text
    assert "Material: White 39, Black 39 (level)" in text
    assert "would win material" not in text
    assert "back-rank" not in text


def test_fix_sends_every_error() -> None:
    text = asyncio.run(
        prompt.ExplainPrompter(None, None, 0, CONFIG).fix(
            [f"schema: e{i}" for i in range(30)]
        )
    )
    assert "e29" in text
    assert "more" not in text
    assert "return the whole corrected JSON object" in text


@needs_stockfish
def test_task_for_player_move(game: Game, engine: Engine) -> None:
    text = asyncio.run(prompt.ExplainPrompter(game, engine, 13, CONFIG).task())
    assert "You (the Player) had Black" in text
    assert "7...b5" in text
    assert game.at(13).fen() in text
    assert "played by you (Black)" in text
    assert "What you played" not in text
    assert "Board facts after" not in text
    assert "Board facts at the end" not in text
    assert "call board_facts and engine_line" in text
    assert (
        "Clocks: Black 15:08.0 after this move; White 15:40.9 after its previous move."
        in text
    )
    assert "inaccuracy" not in text
    assert f"Stockfish's top {CONFIG.top_lines} lines here (depth 8" in text
    assert f"Stockfish's top {CONFIG.top_lines} replies for White after 7...b5" in text
    assert f"gives away more than {CONFIG.tol:g} win points is an error" in text
    assert "tolerance" not in text

    best = engine.judge(game.at(13), San("b5"))
    assert (
        f"Compared with Stockfish's top choice 7...{best.best}, 7...b5 gives away {best.drop} win points."
        in text
    )
    for word in ("best move", "punish", "mistake", "template", "fixed"):
        assert word not in text.lower()


@needs_stockfish
def test_task_for_opponent_move(game: Game, engine: Engine) -> None:
    text = asyncio.run(prompt.ExplainPrompter(game, engine, 14, CONFIG).task())
    assert "played by White (the opponent)" in text
    assert f"Stockfish's top {CONFIG.top_lines} replies for Black after 8.Bb3" in text


@needs_stockfish
def test_task_uses_configured_line_count(game: Game, engine: Engine) -> None:
    config = Config(player="palastiandras", depth=8, top_lines=2, line_plies=3)
    text = asyncio.run(prompt.ExplainPrompter(game, engine, 13, config).task())
    assert "Stockfish's top 2 lines here" in text
    rows = [r for r in text.splitlines() if r.startswith(("  -", "  +"))]
    assert len(rows) == 4
    assert all(len([t for t in r.split()[1:] if not t[0].isdigit()]) <= 3 for r in rows)
