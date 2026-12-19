import chess
import pytest

from hindsight.maia import MODEL, Maia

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


def test_matches_torch_maia3_for_black_to_move(maia: Maia) -> None:
    board = chess.Board()
    for uci in MOVES:
        board.push_uci(uci)

    probs = maia(board, self_elo=1466, oppo_elo=1486)

    assert set(probs) == {m.uci() for m in board.legal_moves}
    assert sum(probs.values()) == pytest.approx(1)
    top = sorted(probs, key=probs.get, reverse=True)[:3]
    assert top == ["d7d6", "b8c6", "c7c6"]
    assert probs["d7d6"] == pytest.approx(0.247416, abs=1e-4)
    assert probs["b8c6"] == pytest.approx(0.180117, abs=1e-4)


def test_ratings_change_the_prediction(maia: Maia) -> None:
    board = chess.Board()
    for uci in MOVES:
        board.push_uci(uci)

    assert maia(board, 1100, 1100) != pytest.approx(maia(board, 1900, 1900), abs=1e-3)
