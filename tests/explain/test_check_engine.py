import asyncio
import copy
import shutil
from collections.abc import Iterator
from typing import Any

import pytest

from hindsight.analysis.engine import Engine, EngineSettings
from hindsight.analysis.game import Game
from hindsight.explain.check import ExplainChecker
from tests.configs import make_config
from tests.explain.test_check import OUTPUT, PGN, PLY, explanation

CONFIG = make_config(engine=EngineSettings(depth=8))

pytestmark = [
    pytest.mark.skipif(not PGN.exists(), reason="test game missing"),
    pytest.mark.skipif(shutil.which("stockfish") is None, reason="stockfish missing"),
]


@pytest.fixture(scope="module")
def game() -> Game:
    return Game.from_pgn(str(PGN), player="palastiandras")


@pytest.fixture(scope="module")
def engine(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Engine]:
    cache = tmp_path_factory.mktemp("engine") / "cache.json"
    with Engine(EngineSettings("stockfish", CONFIG.engine.depth, 1, cache)) as eng:
        yield eng


def run(output: dict[str, Any], game: Game, engine: Engine) -> list[str]:
    return asyncio.run(
        ExplainChecker(game, engine, PLY, CONFIG).check(explanation(game, output))
    )


def with_line(moves: list[dict[str, Any]]) -> dict[str, Any]:
    out = copy.deepcopy(OUTPUT)
    out["sections"][1]["blocks"][1] = {
        "type": "line",
        "id": "main",
        "label": "A line",
        "moves": moves,
    }
    return out


def sans(*moves: str) -> list[dict[str, Any]]:
    return [{"san": m} for m in moves]


def test_valid_output_passes_all_categories(game: Game, engine: Engine) -> None:
    assert run(OUTPUT, game, engine) == []


def test_blunder_in_a_line_is_an_error(game: Game, engine: Engine) -> None:
    errors = run(with_line(sans("g5", "Bg3", "Nxe4")), game, engine)
    assert len(errors) == 1
    assert errors[0].startswith("engine: best: line 'main' move 3 (Nxe4) drops ")
    assert "win points for Black, limit 13.5" in errors[0]


def test_both_sides_are_checked(game: Game, engine: Engine) -> None:
    moves = [*sans("g5", "Bg3"), {"san": "Nxe4", "weak": True}, {"san": "Qf4"}]
    errors = run(with_line(moves), game, engine)
    assert len(errors) == 1
    assert errors[0].startswith("engine: best: line 'main' move 4 (Qf4) drops ")
    assert "win points for White" in errors[0]


def test_weak_move_is_not_checked(game: Game, engine: Engine) -> None:
    moves = [*sans("g5", "Bg3"), {"san": "Nxe4", "weak": True}]
    assert run(with_line(moves), game, engine) == []


def test_game_line_is_never_checked(game: Game, engine: Engine) -> None:
    out = copy.deepcopy(OUTPUT)
    out["sections"][0]["blocks"][1]["moves"] = sans(
        "b5", "Bb3", "d6", "h3", "Nbd7", "a3"
    )
    assert run(out, game, engine) == []


def test_moves_after_leaving_the_game_are_checked(game: Game, engine: Engine) -> None:
    out = copy.deepcopy(OUTPUT)
    out["sections"][0]["blocks"][1]["moves"] = sans("b5", "Bb3", "Nxe4")
    errors = run(out, game, engine)
    assert len(errors) == 1
    assert errors[0].startswith("engine: played: line 'game' move 3 (Nxe4) drops ")
