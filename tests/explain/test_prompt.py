import json
from dataclasses import replace

import pytest

from hindsight.analysis.game import Game
from hindsight.explain import prompt
from hindsight.explain.contract import Draft
from tests.explain.support import PGN


@pytest.fixture
def game() -> Game:
    if not PGN.exists():
        pytest.skip("test game missing")
    return Game.from_pgn(str(PGN), "palastiandras")


def test_the_instructions_hold_the_schema_the_links_and_the_rules() -> None:
    text = prompt.instructions()
    assert json.dumps(Draft.model_json_schema(), indent=2) in text
    for link in ("move:@game:PLY", "move:SAN,SAN,...", "sq:e4"):
        assert link in text
    for rule in (
        "The moves that stockfish and maia return are legal; do not check them.",
        "Do not write the JSON in your thinking; write it once, as your answer.",
    ):
        assert rule in text


def test_task_for_a_move_of_the_player(game: Game) -> None:
    assert prompt.task(game, 13) == (
        "Move to explain: 7...b5, played by Black.\n"
        "White: the opponent, rated 1486.\n"
        "Black: the Player, rated 1466."
    )


def test_task_for_an_opponent_move_without_ratings(game: Game) -> None:
    unrated = replace(game, white_elo=None, black_elo=None)
    assert prompt.task(unrated, 14) == (
        "Move to explain: 8.Bb3, played by White.\n"
        "White: the opponent, rating unknown.\n"
        "Black: the Player, rating unknown."
    )


def test_task_reports_a_zero_rating_not_unknown(game: Game) -> None:
    lines = prompt.task(replace(game, white_elo=0, black_elo=None), 13).splitlines()
    assert lines[1] == "White: the opponent, rated 0."
    assert lines[2] == "Black: the Player, rating unknown."
