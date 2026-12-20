"""The engine check: line moves against Stockfish."""

import chess

from hindsight.analysis.engine import Engine
from hindsight.analysis.game import Game, San
from hindsight.explain.check.walk import lines, parse
from hindsight.explain.config import Config
from hindsight.explain.contract import Explanation, LineBlock, Section


def bare(san: str) -> str:
    return san.rstrip("+#!?")


def errors(
    explanation: Explanation, game: Game, engine: Engine, config: Config
) -> list[str]:
    """Errors in the engine category."""
    x = explanation
    start = game.at(x.ply)
    rest = [bare(game.played(p)) for p in range(x.ply, len(game.moves))]
    out = []
    for s, b in lines(x):
        out += line_errors(s, b, start, rest, engine, config)
    return out


def line_errors(
    s: Section,
    b: LineBlock,
    start: chess.Board,
    rest: list[str],
    engine: Engine,
    config: Config,
) -> list[str]:
    """Moves that drop more than config.tol, skipping weak moves and the prefix that follows the game."""
    out = []
    board = start.copy()
    in_game = True
    for j, m in enumerate(b.moves):
        try:
            move = parse(board, m.san)
        except ValueError:
            break
        in_game = in_game and j < len(rest) and bare(m.san) == rest[j]
        if not in_game and not m.weak:
            jx = engine.judge(board, San(board.san(move)))
            if jx.drop > config.tol:
                side = "White" if board.turn == chess.WHITE else "Black"
                out.append(
                    f"{s.id}: line {b.id!r} move {j + 1} ({m.san}) drops {jx.drop:.1f} win points for {side}, "
                    f"limit {config.tol:g}; Stockfish plays {jx.best}. "
                    f'Use {jx.best}, or if {m.san} is a deliberate weak move, mark it "weak": true'
                )
        board.push(move)
    return out
