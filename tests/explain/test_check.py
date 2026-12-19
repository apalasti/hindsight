import asyncio
import copy
from pathlib import Path
from typing import Any

import pytest

from hindsight.explain.check import ExplainChecker, legal, refs
from hindsight.explain.config import Config
from hindsight.explain.contract import By, Explanation, Section
from hindsight.explain.engine import Judgement
from hindsight.explain.game import Game

PGN = Path(__file__).resolve().parents[2] / "data/explain/games/186802833334.pgn"
PLY = 13
CONFIG = Config(player="palastiandras")

pytestmark = pytest.mark.skipif(not PGN.exists(), reason="test game missing")


class FakeEngine:
    def __init__(self, best: str = "g5", drop: float = 7.0) -> None:
        self.best, self.drop = best, drop

    def judge(self, board: Any, move: Any, multipv: int) -> Judgement:
        return Judgement(self.best, self.drop)


@pytest.fixture(scope="module")
def game() -> Game:
    return Game.from_pgn(str(PGN), player="palastiandras")


OUTPUT: dict[str, Any] = {
    "sections": [
        {
            "id": "played",
            "heading": "What you played: [7...b5](move:b5)",
            "blocks": [
                {
                    "type": "text",
                    "text": "[7...b5](move:b5) attacks the [c4](sq:c4) bishop. "
                    "It steps back with [8.Bb3](move:b5,Bb3) and stays safe.",
                },
                {
                    "type": "line",
                    "id": "game",
                    "label": "The game",
                    "moves": [
                        {"san": "b5", "note": "Attacks the [c4](sq:c4) bishop"},
                        {"san": "Bb3"},
                        {"san": "d6"},
                        {"san": "h3"},
                    ],
                },
            ],
        },
        {
            "id": "best",
            "heading": "The best move: [7...g5](move:g5)",
            "blocks": [
                {
                    "type": "text",
                    "text": "[7...g5](move:g5) attacks the [h4](sq:h4) bishop. After [8.Bg3](move:g5,Bg3) "
                    "[d5](move:g5,Bg3,d5), the [c4](sq:c4) bishop is attacked.",
                },
                {
                    "type": "line",
                    "id": "main",
                    "label": "White's best",
                    "moves": [
                        {"san": "g5"},
                        {"san": "Bg3"},
                        {"san": "d5"},
                        {"san": "Bxe5"},
                        {"san": "Ng4"},
                        {"san": "Bg3"},
                        {"san": "dxc4", "note": "You win the bishop"},
                    ],
                },
            ],
        },
    ],
}


def explanation(game: Game, output: dict[str, Any] | None = None) -> Explanation:
    out = copy.deepcopy(output or OUTPUT)
    return Explanation(
        id=f"{game.id}:{PLY}:b5",
        game=game.id,
        ply=PLY,
        move="b5",
        side="player",
        sections=[Section.model_validate(s) for s in out["sections"]],
        by=By(model=CONFIG.model, engine="stockfish", depth=CONFIG.depth),
    )


def run(module: Any, x: Explanation, game: Game) -> list[str]:
    return module.errors(x, game, None, CONFIG)


@pytest.mark.parametrize("module", [legal, refs])
def test_valid_explanation_passes(module: Any, game: Game) -> None:
    assert run(module, explanation(game), game) == []


def test_check_runs_every_category(game: Game) -> None:
    errors = asyncio.run(
        ExplainChecker(game, FakeEngine("g5", 99.0), PLY, CONFIG).check(
            explanation(game)
        )
    )
    assert errors
    assert all(e.startswith("engine: ") for e in errors)


def test_illegal_line_stops_engine(game: Game) -> None:
    out = copy.deepcopy(OUTPUT)
    out["sections"][1]["blocks"][1]["moves"][2]["san"] = "Qxh2"
    errors = asyncio.run(
        ExplainChecker(game, FakeEngine("g5", 99.0), PLY, CONFIG).check(
            explanation(game, out)
        )
    )
    assert len(errors) == 1
    assert errors[0].startswith(
        "legal: best: line 'main' move 3 (Qxh2) is illegal after g5 Bg3"
    )


def test_illegal_san_in_line(game: Game) -> None:
    out = copy.deepcopy(OUTPUT)
    out["sections"][1]["blocks"][1]["moves"][2]["san"] = "Qxh2"
    errors = run(legal, explanation(game, out), game)
    assert len(errors) == 1
    assert errors[0].startswith(
        "best: line 'main' move 3 (Qxh2) is illegal after g5 Bg3"
    )


def test_check_mark_without_check(game: Game) -> None:
    out = copy.deepcopy(OUTPUT)
    out["sections"][0]["blocks"][1]["moves"][1]["san"] = "Bb3+"
    assert run(legal, explanation(game, out), game) == [
        "played: line 'game' move 2 (Bb3+): written with + but it is not check"
    ]


def test_bad_move_link(game: Game) -> None:
    out = copy.deepcopy(OUTPUT)
    out["sections"][1]["blocks"][0]["text"] = (
        "[7...g5](move:g5) and then [8.Nf3](move:g5,Nf3) is no good."
    )
    errors = run(refs, explanation(game, out), game)
    assert any(
        e.startswith("best.blocks[0]: [8.Nf3](move:g5,Nf3): move 2 (Nf3) is illegal")
        for e in errors
    )


def test_bad_square_and_scheme(game: Game) -> None:
    out = copy.deepcopy(OUTPUT)
    out["sections"][0]["blocks"][0]["text"] = "Look at [i9](sq:i9) and [x](web:foo)."
    errors = run(refs, explanation(game, out), game)
    assert len(errors) == 2


def test_game_link(game: Game) -> None:
    out = copy.deepcopy(OUTPUT)
    out["sections"][0]["blocks"][0]["text"] = (
        "After [7.Qf3](move:@game:12) you chased the bishop."
    )
    assert run(refs, explanation(game, out), game) == []
    out["sections"][0]["blocks"][0]["text"] = (
        "After [7.Qf3](move:@game:999) you chased the bishop."
    )
    assert any("@game:PLY" in e for e in run(refs, explanation(game, out), game))


def test_category_crash_propagates(game: Game, monkeypatch: pytest.MonkeyPatch) -> None:
    def boom(*args: Any) -> list[str]:
        raise KeyError("x")

    monkeypatch.setattr(refs, "errors", boom)
    with pytest.raises(KeyError):
        asyncio.run(
            ExplainChecker(game, FakeEngine(), PLY, CONFIG).check(explanation(game))
        )


def test_null_move_in_line_is_illegal(game: Game) -> None:
    out = copy.deepcopy(OUTPUT)
    out["sections"][0]["blocks"][1]["moves"][1]["san"] = "--"
    errors = run(legal, explanation(game, out), game)
    assert len(errors) == 1
    assert errors[0].startswith("played: line 'game' move 2 (--) is illegal")


def test_null_move_in_link_is_illegal(game: Game) -> None:
    out = copy.deepcopy(OUTPUT)
    out["sections"][0]["blocks"][0]["text"] = "After [b5](move:b5,--) nothing."
    errors = run(refs, explanation(game, out), game)
    assert any("[b5](move:b5,--): move 2 (--) is illegal" in e for e in errors)
