import chess

from hindsight.explain.facts import facts


def test_start_position() -> None:
    result = facts(chess.Board())
    assert result.turn == "white"
    assert result.material == {"white": 39, "black": 39}
    assert result.checks == result.captures == result.pinned == []
    assert len(result.pieces) == 30
    assert not result.checkmate


def test_pin_attackers_defenders() -> None:
    board = chess.Board(
        "r1bqkbnr/pppp1ppp/2n5/1B2p3/4P3/5N2/PPPP1PPP/RNBQK2R b KQkq - 3 3"
    )
    board.push_san("d6")
    result = facts(board)
    assert "Nc6" in result.pinned
    knight = next(p for p in result.pieces if p.square == "c6")
    assert knight.piece == "Nc6"
    assert knight.color == "black"
    assert knight.attackers == ["Bb5"]
    assert knight.defenders == ["b7"]
    assert "Bxc6+" in result.checks


def test_undefended_and_checks() -> None:
    board = chess.Board("4k3/8/8/3q4/8/8/3R4/4K3 b - - 0 1")
    result = facts(board)
    queen = next(p for p in result.pieces if p.square == "d5")
    assert (queen.attackers, queen.defenders) == (["Rd2"], [])
    assert "Qxd2+" in result.checks


def test_kings_and_mate() -> None:
    board = chess.Board("6k1/5ppp/8/8/8/8/8/R5K1 w - - 0 1")
    before = facts(board)
    black = next(k for k in before.kings if k.color == "black")
    assert black.square == "g8"
    assert black.flight_squares == ["f8", "h8"]

    board.push_san("Ra8#")
    after = facts(board)
    black = next(k for k in after.kings if k.color == "black")
    assert black.in_check
    assert black.flight_squares == []
    assert after.checkmate
