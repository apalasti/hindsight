"""Shared helpers to walk an explanation and resolve its links."""

import re
from collections.abc import Iterator

import chess

from hindsight.explain.contract import (
    Explanation,
    LineBlock,
    Section,
    TextBlock,
)
from hindsight.explain.game import Game

LINK = re.compile(r"\[([^\]]*)\]\(([a-z]+):([^)\s]*)\)")
SQUARE = re.compile(r"^[a-h][1-8]$")
GAME_REF = re.compile(r"^@game:(\d+)$")


def sans(block: LineBlock) -> list[str]:
    """A line block's SAN moves."""
    return [m.san for m in block.moves]


def lines(x: Explanation) -> Iterator[tuple[Section, LineBlock]]:
    """Every (section, line block) pair."""
    for s in x.sections:
        for b in s.blocks:
            if isinstance(b, LineBlock):
                yield s, b


def texts(section: Section) -> Iterator[tuple[str, str]]:
    """(field, markdown) for every text field of a section."""
    yield "heading", section.heading
    for i, b in enumerate(section.blocks):
        if isinstance(b, TextBlock):
            yield f"blocks[{i}]", b.text
        else:
            for j, mv in enumerate(b.moves):
                if mv.note:
                    yield f"blocks[{i}].moves[{j}].note", mv.note


def fields(x: Explanation) -> Iterator[tuple[str, str]]:
    """(section id.field, markdown) for every text field."""
    for s in x.sections:
        for f, md in texts(s):
            yield f"{s.id}.{f}", md


def parse(board: chess.Board, san: str) -> chess.Move:
    """A legal move from SAN; raises ValueError, also for the null move."""
    move = board.parse_san(san)
    if not move:
        raise ValueError(f"null move {san!r}")
    return move


def capture_ok(board: chess.Board, san: str, move: chess.Move) -> bool:
    """Whether SAN has an x exactly when the move captures."""
    return ("x" in san) == board.is_capture(move)


def play(board: chess.Board, path: list[str]) -> chess.Board | None:
    """Board after the SAN path, or None if a move is illegal or marks a capture wrongly."""
    board = board.copy()
    for san in path:
        try:
            move = parse(board, san)
        except ValueError:
            return None
        if not capture_ok(board, san, move):
            return None
        board.push(move)
    return board


def game_ply(target: str, game: Game) -> int | None:
    """PLY of a move:@game:PLY target that names a game move, else None."""
    m = GAME_REF.match(target)
    if not m:
        return None
    p = int(m.group(1))
    return p if p < len(game.moves) else None


def resolve(target: str, ply: int, game: Game) -> chess.Board | None:
    """Board a move target leads to, or None if the target is illegal."""
    if target.startswith("@game:"):
        p = game_ply(target, game)
        return None if p is None else play(game.board(p), [game.played(p)])
    return play(game.board(ply), target.split(",")) if target else None
