import re
from pathlib import Path

import chess
import pytest

from hindsight.analysis.game import Game, IllegalPathError, San

PGN = Path(__file__).resolve().parents[2] / "data/explain/games/186802833334.pgn"
PLAYER = "palastiandras"

pytestmark = pytest.mark.skipif(not PGN.exists(), reason="sample PGN missing")


@pytest.fixture
def game() -> Game:
    return Game.from_pgn(str(PGN), PLAYER)


def test_headers_and_id(game: Game) -> None:
    assert game.id == "186802833334"
    assert (game.white, game.black) == ("Nice66_Come", PLAYER)
    assert len(game.moves) == len(game.comments) == 71


@pytest.mark.parametrize(
    ("site", "expected"),
    [
        ("https://lichess.org/abcd1234", "abcd1234"),
        ("Chess.com", None),
        ("Internet/ICC", None),
    ],
)
def test_id_from_site_or_hash(tmp_path: Path, site: str, expected: str | None) -> None:
    pgn = tmp_path / "game.pgn"
    pgn.write_text(f'[Site "{site}"]\n[White "a"]\n[Black "b"]\n\n1. e4 e5 *\n')
    other = tmp_path / "other.pgn"
    other.write_text(f'[Site "{site}"]\n[White "a"]\n[Black "b"]\n\n1. d4 d5 *\n')
    first, second = Game.from_pgn(str(pgn)).id, Game.from_pgn(str(other)).id
    if expected:
        assert first == second == expected
    else:
        assert re.fullmatch(r"[0-9a-f]{12}", first)
        assert first != second
        assert Game.from_pgn(str(pgn)).id == first


def test_board_played_color_mover(game: Game) -> None:
    assert game.at(0) == chess.Board()
    assert game.played(13) == "b5"
    assert game.move_label(13) == "7...b5"
    assert game.move_label(14) == "8.Bb3"
    assert game.color(13) == "black"
    assert game.color(12) == "white"
    assert game.mover(13) == "player"
    assert game.mover(12) == "opponent"
    board = game.at(13)
    board.push_san("a6")
    assert game.at(13).piece_at(chess.A6) is None


def test_mover_needs_known_player(game: Game) -> None:
    with pytest.raises(ValueError, match="no player set"):
        Game.from_pgn(str(PGN)).mover(13)
    with pytest.raises(ValueError, match="neither White"):
        Game.from_pgn(str(PGN), "someone").mover(13)
    assert Game.from_pgn(str(PGN), "PALASTIANDRAS").mover(13) == "player"


def test_clocks(game: Game) -> None:
    assert game.clocks(0) == pytest.approx(909.1)
    assert game.clocks(13) == pytest.approx(908.0)


def test_at_path(game: Game) -> None:
    board = game.at(13, [San("b5"), San("Bb3")])
    assert board == game.at(15)


def test_at_carries_the_move_stack(game: Game) -> None:
    assert game.at(15).move_stack == game.moves[:15]
    assert game.at(13, [San("b5"), San("Bb3")]).move_stack == game.at(15).move_stack


def test_at_end_is_the_final_position(game: Game) -> None:
    assert game.at(len(game.moves)).move_stack == game.moves


@pytest.mark.parametrize("ply", [-1, 72])
def test_at_outside_the_game(game: Game, ply: int) -> None:
    with pytest.raises(IndexError, match="outside the game"):
        game.at(ply)


def test_at_path_illegal(game: Game) -> None:
    with pytest.raises(IllegalPathError, match=r"move 2 of the path, Qxh7"):
        game.at(13, [San("b5"), San("Qxh7")])


def test_at_path_null_move(game: Game) -> None:
    for null in ("--", "Z0", "0000"):
        with pytest.raises(IllegalPathError, match=r"move 2 of the path"):
            game.at(13, [San("b5"), San(null), San("Bb3")])


def test_ply_of(game: Game) -> None:
    assert game.ply_of("7", PLAYER) == 13
    assert game.ply_of("7.", None) == 12
    assert game.ply_of("7...", None) == 13
    assert game.ply_of("1.", None) == 0


@pytest.mark.parametrize(
    ("text", "player", "message"),
    [
        ("7", None, "no player"),
        ("7", "someone", "neither"),
        ("7x", PLAYER, "cannot read"),
        ("0.", PLAYER, "cannot read"),
        ("99", PLAYER, "not in the game"),
        ("36...", PLAYER, "not in the game"),
    ],
)
def test_ply_of_errors(game: Game, text: str, player: str | None, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        game.ply_of(text, player)


def test_ratings_from_headers(game: Game, tmp_path: Path) -> None:
    assert (game.white_elo, game.black_elo) == (1486, 1466)
    pgn = tmp_path / "game.pgn"
    pgn.write_text('[White "a"]\n[Black "b"]\n[WhiteElo "?"]\n\n1. e4 e5 *\n')
    bare = Game.from_pgn(str(pgn))
    assert (bare.white_elo, bare.black_elo) == (None, None)


def test_header_fields(game: Game) -> None:
    assert game.url == "https://www.chess.com/game/live/186802833334"
    assert game.time_control == "900+10"
    assert game.date == "2026.11.08"
    assert game.result == "1-0"


def test_header_defaults(tmp_path: Path) -> None:
    pgn = tmp_path / "game.pgn"
    pgn.write_text('[Site "Chess.com"]\n[White "a"]\n[Black "b"]\n\n1. e4 e5 *\n')
    bare = Game.from_pgn(str(pgn))
    assert (bare.url, bare.time_control, bare.date) == (None, "-", "????.??.??")


@pytest.mark.parametrize("stored", ["*", "2-0", "", "1/2"])
def test_unknown_result_is_star(tmp_path: Path, stored: str) -> None:
    pgn = tmp_path / "game.pgn"
    pgn.write_text(f'[Result "{stored}"]\n[White "a"]\n[Black "b"]\n\n1. e4 e5 *\n')
    assert Game.from_pgn(str(pgn)).result == "*"


def test_player_color_is_public(game: Game) -> None:
    assert game.player_color("PALASTIANDRAS") == "black"
    assert game.player_color("nice66_come") == "white"


def test_sans_match_played(game: Game) -> None:
    assert game.sans() == [game.played(i) for i in range(len(game.moves))]
