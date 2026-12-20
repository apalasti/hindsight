"""The three tools the model calls: stockfish, maia and view_board."""

from collections.abc import Callable

import chess

from hindsight.analysis.engine import Engine, Line
from hindsight.analysis.game import Game, IllegalPathError, San
from hindsight.analysis.maia import Maia
from hindsight.explain.facts import facts, piece_name

Tool = Callable[[list[str]], str]

TOP_LINES = 3
LINE_PLIES = 10
MAIA_MASS = 0.9
MAIA_MOVES = 5

PIECE_ORDER = (
    chess.KING,
    chess.QUEEN,
    chess.ROOK,
    chess.BISHOP,
    chess.KNIGHT,
    chess.PAWN,
)
MATERIAL_NOUNS = {
    chess.QUEEN: "queen",
    chess.ROOK: "rook",
    chess.BISHOP: "bishop",
    chess.KNIGHT: "knight",
    chess.PAWN: "pawn",
}
NUMBERS = ["a", "two", "three", "four", "five", "six", "seven", "eight", "nine"]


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
        """The board after a path of SAN moves from the explanation's position: picture, piece list and board facts.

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


def _material(board: chess.Board) -> str:
    clauses = []
    for color, name in ((chess.WHITE, "White"), (chess.BLACK, "Black")):
        parts = []
        for piece_type, noun in MATERIAL_NOUNS.items():
            mine = len(board.pieces(piece_type, color))
            theirs = len(board.pieces(piece_type, not color))
            if mine > theirs:
                n = mine - theirs
                parts.append(f"{NUMBERS[n - 1]} {noun if n == 1 else f'{noun}s'}")
        if parts:
            lead = (
                parts[0]
                if len(parts) == 1
                else f"{', '.join(parts[:-1])} and {parts[-1]}"
            )
            clauses.append(f"{name} is up {lead}")
    return f"Material: {'; '.join(clauses) or 'equal'}."


def _pieces(board: chess.Board, color: chess.Color) -> str:
    names = []
    for piece_type in PIECE_ORDER:
        squares = sorted(board.pieces(piece_type, color), key=chess.square_name)
        names += [piece_name(board, s) for s in squares]
    return f"{'White' if color else 'Black'} pieces: {', '.join(names)}"


def render_board(board: chess.Board) -> str:
    """The side to move, the board picture, piece lists, material and board facts."""
    f = facts(board)
    side = f.turn.title()
    rows = [f"{side} to move."]
    if f.checkmate:
        rows.append(f"{side} is checkmated.")
    rows += [
        ascii_board(board),
        _pieces(board, chess.WHITE),
        _pieces(board, chess.BLACK),
        _material(board),
        "Attacked pieces (attackers are enemy pieces, defenders own pieces):",
    ]
    attacked = [p for p in f.pieces if p.attackers]
    for p in attacked:
        bits = [f"attacked by {', '.join(p.attackers)}"]
        bits.append(
            f"defended by {', '.join(p.defenders)}" if p.defenders else "UNDEFENDED"
        )
        if p.piece in f.pinned:
            bits.append("PINNED to its king")
        rows.append(f"  {p.color} {p.piece}: {'; '.join(bits)}")
    if not attacked:
        rows.append("  none")

    for color in ("white", "black"):
        idle = [
            p.piece
            for p in f.pieces
            if p.color == color and not p.attackers and not p.defenders
        ]
        rows.append(
            f"Undefended {color} pieces not under attack: {', '.join(idle) or 'none'}"
        )
    other_pins = [p for p in f.pinned if p not in {q.piece for q in attacked}]
    if other_pins:
        rows.append(f"Also pinned to their king: {', '.join(other_pins)}")
    rows.append("Kings:")
    for k in f.kings:
        bits = [f"safe flight squares: {', '.join(k.flight_squares) or 'none'}"]
        if k.in_check:
            bits.insert(0, "IN CHECK")
        if k.attacked_neighbours:
            bits.append(
                f"enemy attacks squares next to it: {', '.join(k.attacked_neighbours)}"
            )
        rows.append(f"  {k.color} king on {k.square}: {'; '.join(bits)}")
    rows.append(f"{side} checks: {', '.join(f.checks) or 'none'}")
    rows.append(f"{side} captures: {', '.join(f.captures) or 'none'}")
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
