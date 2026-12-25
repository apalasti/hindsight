import dataclasses
import inspect
import shutil
from pathlib import Path

import chess
import pytest

from hindsight.analysis.engine import Engine, EngineSettings, Line
from hindsight.analysis.game import Game, San
from hindsight.analysis.maia import MODEL, Maia
from hindsight.explain import tools

PGN = Path(__file__).resolve().parents[2] / "data/explain/games/186802833334.pgn"
PLY = 13
STOCKFISH = shutil.which("stockfish")

needs_game = pytest.mark.skipif(not PGN.exists(), reason="test game missing")
needs_stockfish = pytest.mark.skipif(STOCKFISH is None, reason="stockfish missing")
needs_maia = pytest.mark.skipif(not MODEL.exists(), reason="maia model missing")


def sans(*moves: str) -> list[San]:
    return [San(m) for m in moves]


def test_render_lines_cuts_to_ten_plies_and_shows_raw_scores() -> None:
    twelve = sans(
        *[
            "e4",
            "e5",
            "Nf3",
            "Nc6",
            "Bb5",
            "a6",
            "Ba4",
            "Nf6",
            "O-O",
            "Be7",
            "Re1",
            "b5",
        ]
    )
    lines = [
        Line(cp=-45, mate=None, uci=[], san=twelve),
        Line(cp=None, mate=-3, uci=[], san=sans("Qxh2+", "Kf1", "Qh1#")),
    ]
    assert tools.render_lines(chess.Board(), lines) == (
        "White to move. Scores are from White's view.\n"
        "cp -45: e4 e5 Nf3 Nc6 Bb5 a6 Ba4 Nf6 O-O Be7\n"
        "mate -3: Qxh2+ Kf1 Qh1#"
    )


def test_render_lines_header_names_black_to_move() -> None:
    board = chess.Board()
    board.push_san("e4")
    line = Line(cp=0, mate=None, uci=[], san=sans("e5"))
    assert tools.render_lines(board, [line]).splitlines()[0] == (
        "Black to move. Scores are from White's view."
    )


def test_render_lines_on_a_finished_game() -> None:
    board = chess.Board()
    for move in ("f3", "e5", "g4", "Qh4#"):
        board.push_san(move)
    assert tools.render_lines(board, []) == "The game is over here (0-1)."


def probabilities(*values: float) -> dict[San, float]:
    return {San(f"m{i}"): v for i, v in enumerate(values)}


def test_render_probabilities_stops_after_the_move_that_crosses_ninety_percent() -> (
    None
):
    text = tools.render_probabilities(
        chess.Board(), probabilities(0.5, 0.3, 0.15, 0.05)
    )
    assert text == "White to move.\nm0 50%, m1 30%, m2 15%"


def test_render_probabilities_stops_at_five_moves() -> None:
    text = tools.render_probabilities(chess.Board(), probabilities(*[0.1] * 8))
    assert text.splitlines()[1] == "m0 10%, m1 10%, m2 10%, m3 10%, m4 10%"


def test_render_probabilities_shows_tiny_values_as_under_one_percent() -> None:
    board = chess.Board()
    board.push_san("e4")
    text = tools.render_probabilities(board, probabilities(0.7, 0.004, 0.296))
    assert text == "Black to move.\nm0 70%, m1 <1%, m2 30%"


def test_render_board_start_position() -> None:
    rows = tools.render_board(chess.Board()).splitlines()
    assert rows[0] == "White to move."
    assert rows[1] == "8 r n b q k b n r"
    assert rows[9] == "  a b c d e f g h   (upper case = White)"
    assert rows[10:] == [
        "Castling rights: White O-O and O-O-O; Black O-O and O-O-O.",
        "En passant: none.",
        "Halfmoves since the last capture or pawn move: 0.",
        "Move number: 1.",
    ]


def test_render_board_state_after_lost_castling_rights() -> None:
    board = chess.Board("r3k2r/8/8/8/8/8/8/R3K2R b Kq - 7 23")
    assert tools.render_board(board).splitlines()[10:] == [
        "Castling rights: White O-O; Black O-O-O.",
        "En passant: none.",
        "Halfmoves since the last capture or pawn move: 7.",
        "Move number: 23.",
    ]


def test_render_board_en_passant_only_when_legal() -> None:
    board = chess.Board()
    for move in ("e4", "a6", "e5", "d5"):
        board.push_san(move)
    assert "En passant: possible on d6." in tools.render_board(board).splitlines()


def test_render_board_checkmate() -> None:
    board = chess.Board()
    for move in ("f3", "e5", "g4", "Qh4#"):
        board.push_san(move)
    rows = tools.render_board(board).splitlines()
    assert rows[:2] == ["White to move.", "White is checkmated."]


@pytest.fixture
def game() -> Game:
    return Game.from_pgn(str(PGN), player="palastiandras")


@needs_game
def test_the_three_tools_have_names_signatures_and_docstrings(game: Game) -> None:
    class Unused:
        pass

    found = [
        tools.stockfish(game, PLY, Unused()),  # ty: ignore[invalid-argument-type]
        tools.maia(game, PLY, Unused()),  # ty: ignore[invalid-argument-type]
        tools.view_board(game, PLY),
    ]
    assert [t.__name__ for t in found if inspect.isfunction(t)] == [
        "stockfish",
        "maia",
        "view_board",
    ]
    for t in found:
        assert list(inspect.signature(t).parameters) == ["path"]
        assert t.__doc__
        assert "Args:" in t.__doc__


@needs_game
def test_view_board_and_its_illegal_path(game: Game) -> None:
    view = tools.view_board(game, PLY)
    assert view(["b5"]).startswith("White to move.")
    bad = view(["b5", "Qxh7"])
    assert bad.startswith("error: move 2 of the path, Qxh7, is illegal in ")
    assert "Legal moves:" in bad


@needs_game
@needs_stockfish
def test_stockfish_tool(game: Game, tmp_path: Path) -> None:
    with Engine(
        EngineSettings(
            stockfish=STOCKFISH or "stockfish",
            depth=8,
            threads=1,
            cache=tmp_path / "c.json",
        )
    ) as engine:
        stockfish = tools.stockfish(game, PLY, engine)
        text = stockfish(["b5", "Bb3"])
        bad = stockfish(["e4"])
    header, *rows = text.splitlines()
    assert header == "Black to move. Scores are from White's view."
    assert len(rows) == tools.TOP_LINES
    for row in rows:
        score, moves = row.split(": ")
        assert score.startswith(("cp ", "mate "))
        assert 1 <= len(moves.split()) <= tools.LINE_PLIES
    assert bad.startswith("error:")
    assert "e4" in bad


@needs_game
@needs_maia
def test_maia_tool_uses_the_side_to_move_as_self(game: Game) -> None:
    model = Maia()
    maia = tools.maia(game, PLY, model)
    board = game.at(PLY)
    expected = tools.render_probabilities(board, model.probabilities(board, 1466, 1486))
    assert maia([]) == expected
    assert maia([]) == ("Black to move.\nBe7 44%, d5 23%, d6 12%, b5 8%, g5 8%")
    assert maia(["e4"]).startswith("error:")


@needs_game
@needs_maia
def test_maia_tool_without_ratings_or_at_game_end(game: Game) -> None:
    unrated = dataclasses.replace(game, white_elo=None)
    assert tools.maia(unrated, PLY, Maia())([]).startswith("error:")
