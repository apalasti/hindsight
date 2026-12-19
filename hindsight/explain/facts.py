"""Structured board facts from python-chess, with no text and no engine."""

from dataclasses import dataclass, field

import chess

VALUE = {
    chess.PAWN: 1,
    chess.KNIGHT: 3,
    chess.BISHOP: 3,
    chess.ROOK: 5,
    chess.QUEEN: 9,
    chess.KING: 0,
}


@dataclass(frozen=True)
class PieceFacts:
    """One non-king piece, named like Bc4 or e5, with the enemy pieces attacking it and its own pieces defending it."""

    square: str
    piece: str
    color: str
    attackers: list[str] = field(default_factory=list)
    defenders: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class KingFacts:
    """King safety for one side; flight squares are empty or enemy-occupied squares the enemy does not attack."""

    color: str
    square: str
    in_check: bool
    flight_squares: list[str] = field(default_factory=list)
    attacked_neighbours: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Facts:
    """Facts about one position; checks and captures are SAN moves for the side to move."""

    turn: str
    material: dict[str, int]
    pieces: list[PieceFacts]
    pinned: list[str]
    kings: list[KingFacts]
    checks: list[str]
    captures: list[str]
    checkmate: bool = False


def _color(color: chess.Color) -> str:
    return "white" if color == chess.WHITE else "black"


def piece_name(board: chess.Board, square: chess.Square) -> str:
    """Name a piece like Bc4, or e5 for a pawn."""
    piece = board.piece_at(square)
    if piece is None:
        raise ValueError(f"no piece on {chess.square_name(square)}")
    letter = "" if piece.piece_type == chess.PAWN else piece.symbol().upper()
    return f"{letter}{chess.square_name(square)}"


def _pieces(board: chess.Board) -> list[PieceFacts]:
    out = []
    for square, piece in sorted(board.piece_map().items()):
        if piece.piece_type == chess.KING:
            continue
        out.append(
            PieceFacts(
                square=chess.square_name(square),
                piece=piece_name(board, square),
                color=_color(piece.color),
                attackers=[
                    piece_name(board, s)
                    for s in board.attackers(not piece.color, square)
                ],
                defenders=[
                    piece_name(board, s) for s in board.attackers(piece.color, square)
                ],
            )
        )
    return out


def _kings(board: chess.Board) -> list[KingFacts]:
    out = []
    for color in (chess.WHITE, chess.BLACK):
        king = board.king(color)
        if king is None:
            continue
        kingless = board.copy()
        kingless.remove_piece_at(king)
        around = chess.SquareSet(chess.BB_KING_ATTACKS[king])
        flight = [
            s
            for s in around
            if board.color_at(s) != color and not kingless.is_attacked_by(not color, s)
        ]
        out.append(
            KingFacts(
                color=_color(color),
                square=chess.square_name(king),
                in_check=board.turn == color and board.is_check(),
                flight_squares=[chess.square_name(s) for s in flight],
                attacked_neighbours=[
                    chess.square_name(s)
                    for s in around
                    if board.is_attacked_by(not color, s)
                ],
            )
        )
    return out


def facts(board: chess.Board) -> Facts:
    """Compute the facts for a position."""
    material = {
        _color(color): sum(
            VALUE[p.piece_type] for p in board.piece_map().values() if p.color == color
        )
        for color in (chess.WHITE, chess.BLACK)
    }

    checks, captures = [], []
    for move in board.legal_moves:
        if board.gives_check(move):
            checks.append(board.san(move))
        elif board.is_capture(move):
            captures.append(board.san(move))
    return Facts(
        turn=_color(board.turn),
        material=material,
        pieces=_pieces(board),
        pinned=[
            piece_name(board, s)
            for s, p in sorted(board.piece_map().items())
            if p.piece_type != chess.KING and board.is_pinned(p.color, s)
        ],
        kings=_kings(board),
        checks=checks,
        captures=captures,
        checkmate=board.is_checkmate(),
    )
