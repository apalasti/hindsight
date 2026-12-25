import chess
import pytest

from hindsight.analysis.game import San
from hindsight.analysis.maia import MODEL, Maia

pytestmark = pytest.mark.skipif(
    not MODEL.exists(), reason="models/maia3-23m.onnx is not on this machine"
)

MOVES = [
    "e2e4",
    "e7e5",
    "f1c4",
    "g8f6",
    "b1c3",
    "f8c5",
    "d2d3",
    "e8g8",
    "c1g5",
    "h7h6",
    "g5h4",
]


@pytest.fixture(scope="module")
def maia() -> Maia:
    return Maia()


def played(moves: list[str]) -> chess.Board:
    board = chess.Board()
    for uci in moves:
        board.push_uci(uci)
    return board


def test_matches_torch_maia3_for_black_to_move(maia: Maia) -> None:
    board = played(MOVES)

    probs = maia.probabilities(board, 1466, 1486)

    assert set(probs) == {board.san(m) for m in board.legal_moves}
    assert sum(probs.values()) == pytest.approx(1)
    assert list(probs)[:3] == ["d6", "Nc6", "c6"]
    assert probs[San("d6")] == pytest.approx(0.247416, abs=1e-4)
    assert probs[San("Nc6")] == pytest.approx(0.180117, abs=1e-4)


def test_most_likely_move_comes_first(maia: Maia) -> None:
    values = list(maia.probabilities(played(MOVES), 1466, 1486).values())
    assert values == sorted(values, reverse=True)


def test_ratings_change_the_prediction(maia: Maia) -> None:
    board = played(MOVES)

    assert maia.probabilities(board, 1100, 1100) != pytest.approx(
        maia.probabilities(board, 1900, 1900), abs=1e-3
    )


def test_a_transposition_is_not_served_from_the_other_history(maia: Maia) -> None:
    first = played(["g1f3", "g8f6", "b1c3", "b8c6"])
    second = played(["b1c3", "b8c6", "g1f3", "g8f6"])
    assert first.board_fen() == second.board_fen()

    for board in (first, second, first):
        assert maia.probabilities(board, 1500, 1500) == Maia().probabilities(
            board, 1500, 1500
        )
    assert Maia().probabilities(first, 1500, 1500) != pytest.approx(
        Maia().probabilities(second, 1500, 1500), abs=1e-6
    )


def test_changing_a_result_does_not_change_the_next_one(maia: Maia) -> None:
    board = played(MOVES)
    probs = maia.probabilities(board, 1466, 1486)
    probs.clear()
    assert len(maia.probabilities(board, 1466, 1486)) == len(list(board.legal_moves))
