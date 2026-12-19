"""The legal check."""

from hindsight.explain.check.walk import capture_ok, lines, parse, sans
from hindsight.explain.config import Config
from hindsight.explain.contract import Explanation
from hindsight.explain.engine import Engine
from hindsight.explain.game import Game


def errors(
    explanation: Explanation, game: Game, engine: Engine, config: Config
) -> list[str]:
    """Errors in the legal category."""
    out = []
    start = game.board(explanation.ply)
    for s, b in lines(explanation):
        board = start.copy()
        path = sans(b)
        for j, san in enumerate(path):
            at = f"{s.id}: line {b.id!r} move {j + 1} ({san})"
            before = (
                " ".join(path[:j])
                or "the start (the position before the move explained)"
            )

            try:
                move = parse(board, san)
            except ValueError:
                legal = ", ".join(sorted(board.san(m) for m in board.legal_moves))
                out.append(
                    f"{at} is illegal after {before}; legal moves there: {legal}"
                )
                break
            if not capture_ok(board, san, move):
                want = (
                    "takes nothing, so drop the x"
                    if "x" in san
                    else "is a capture, so write it with x"
                )
                out.append(f"{at}: {board.san(move)} {want}")
                break

            board.push(move)
            if san.endswith("#") and not board.is_checkmate():
                out.append(f"{at}: written with # but it is not mate")
            elif san.endswith("+") and not board.is_check():
                out.append(f"{at}: written with + but it is not check")
    return out
