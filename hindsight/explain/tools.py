"""The three tools the model calls: stockfish, maia and view_board."""

from collections.abc import Callable

import chess

from hindsight.analysis.engine import Engine, Line
from hindsight.analysis.game import Game, IllegalPathError, San
from hindsight.analysis.maia import Maia

Tool = Callable[[list[str]], str]

TOP_LINES = 3
LINE_PLIES = 10
MAIA_MASS = 0.9
MAIA_MOVES = 5


def _board(game: Game, ply: int, path: list[str]) -> chess.Board | str:
    try:
        return game.at(ply, [San(s) for s in path])
    except IllegalPathError as e:
        return f"error: {e}"


def stockfish(game: Game, ply: int, engine: Engine) -> Tool:
    def stockfish(path: list[str]) -> str:
        """Stockfish's best lines after a path of SAN moves from the explanation's position; [] is the position itself.

        Args:
            path: SAN moves played from the explanation's position (the position before the move explained), e.g. ["b5", "Bb3"]; [] means the position itself.
        """
        board = _board(game, ply, path)
        if isinstance(board, str):
            return board
        return render_lines(board, engine.lines(board, TOP_LINES))

    return stockfish


def maia(game: Game, ply: int, model: Maia) -> Tool:
    def maia(path: list[str]) -> str:
        """The moves a human at the game's ratings would likely play after a path of SAN moves from the explanation's position.

        Args:
            path: SAN moves played from the explanation's position (the position before the move explained), e.g. ["b5", "Bb3"]; [] means the position itself.
        """
        board = _board(game, ply, path)
        if isinstance(board, str):
            return board
        if board.is_game_over():
            return f"The game is over here ({board.result()})."
        mover, other = ("white", "black") if board.turn else ("black", "white")
        self_elo, oppo_elo = game.elo(mover), game.elo(other)
        if self_elo is None or oppo_elo is None:
            return (
                "error: the game has no rating for White or Black, so maia cannot run"
            )
        return render_probabilities(
            board, model.probabilities(board, self_elo, oppo_elo)
        )

    return maia


def view_board(game: Game, ply: int) -> Tool:
    def view_board(path: list[str]) -> str:
        """The board after a path of SAN moves from the explanation's position: side to move, picture, castling rights, en passant and move counters.

        Args:
            path: SAN moves played from the explanation's position (the position before the move explained), e.g. ["b5", "Bb3"]; [] means the position itself.
        """
        board = _board(game, ply, path)
        if isinstance(board, str):
            return board
        return render_board(board)

    return view_board


def render_lines(board: chess.Board, lines: list[Line]) -> str:
    """Stockfish's lines, best first, with raw scores from White's view."""
    if not lines:
        return f"The game is over here ({board.result()})."
    rows = [
        f"{'White' if board.turn else 'Black'} to move. Scores are from White's view."
    ]
    for line in lines:
        score = f"cp {line.cp}" if line.mate is None else f"mate {line.mate}"
        rows.append(f"{score}: {' '.join(line.san[:LINE_PLIES])}")
    return "\n".join(rows)


def render_probabilities(board: chess.Board, probabilities: dict[San, float]) -> str:
    """The likeliest human moves, most likely first, until they hold MAIA_MASS or there are MAIA_MOVES."""
    shown: list[str] = []
    total = 0.0
    for san, p in probabilities.items():
        shown.append(f"{san} {f'{p:.0%}' if round(p * 100) else '<1%'}")
        total += p
        if total >= MAIA_MASS or len(shown) == MAIA_MOVES:
            break
    return f"{'White' if board.turn else 'Black'} to move.\n{', '.join(shown)}"


def _castling(board: chess.Board, color: chess.Color) -> str:
    sides = []
    if board.has_kingside_castling_rights(color):
        sides.append("O-O")
    if board.has_queenside_castling_rights(color):
        sides.append("O-O-O")
    return " and ".join(sides) or "none"


def _en_passant(board: chess.Board) -> str:
    if board.ep_square is None or not board.has_legal_en_passant():
        return "none"
    return f"possible on {chess.square_name(board.ep_square)}"


def render_board(board: chess.Board) -> str:
    """The side to move, the board picture and the rest of the FEN state in words."""
    side = "White" if board.turn else "Black"
    rows = [f"{side} to move."]
    if board.is_checkmate():
        rows.append(f"{side} is checkmated.")
    rows += [
        ascii_board(board),
        f"Castling rights: White {_castling(board, chess.WHITE)}; Black {_castling(board, chess.BLACK)}.",
        f"En passant: {_en_passant(board)}.",
        f"Halfmoves since the last capture or pawn move: {board.halfmove_clock}.",
        f"Move number: {board.fullmove_number}.",
    ]
    return "\n".join(rows)


def ascii_board(board: chess.Board) -> str:
    rows = []
    for rank in range(7, -1, -1):
        cells = (
            p.symbol() if (p := board.piece_at(chess.square(f, rank))) else "."
            for f in range(8)
        )
        rows.append(f"{rank + 1} " + " ".join(cells))
    rows.append("  a b c d e f g h   (upper case = White)")
    return "\n".join(rows)
