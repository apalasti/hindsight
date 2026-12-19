"""The refs check: links."""

from hindsight.explain.check.walk import (
    LINK,
    SQUARE,
    capture_ok,
    fields,
    game_ply,
    parse,
    resolve,
)
from hindsight.explain.config import Config
from hindsight.explain.contract import Explanation
from hindsight.explain.engine import Engine
from hindsight.explain.game import Game


def errors(
    explanation: Explanation, game: Game, engine: Engine, config: Config
) -> list[str]:
    """Errors in the refs category."""
    return links(explanation, game)


def links(x: Explanation, game: Game) -> list[str]:
    """Every link has a known scheme and a valid target."""
    out = []
    ply = x.ply
    for where, md in fields(x):
        for label, scheme, target in LINK.findall(md):
            link = f"[{label}]({scheme}:{target})"
            if scheme == "sq":
                if not SQUARE.match(target):
                    out.append(
                        f"{where}: {link}: {target!r} is not a square; write sq:e4"
                    )
            elif scheme == "move":
                if target.startswith("@game:"):
                    if game_ply(target, game) is None:
                        out.append(
                            f"{where}: {link}: want move:@game:PLY with PLY from 0 to {len(game.moves) - 1}"
                        )
                elif resolve(target, ply, game) is None:
                    out.append(f"{where}: {link}: {path_error(target, ply, game)}")
            else:
                out.append(
                    f"{where}: {link}: unknown link scheme {scheme!r}; use move: or sq:"
                )
    return out


def path_error(target: str, ply: int, game: Game) -> str:
    """Why a move path is illegal from the explanation's position."""
    path = target.split(",")
    board = game.board(ply)
    for j, san in enumerate(path):
        try:
            move = parse(board, san)
        except ValueError:
            before = ",".join(path[:j]) or "the explanation's position"
            return (
                f"move {j + 1} ({san}) is illegal after {before}; a move: path is comma-separated SAN "
                "starting from the position before the move explained"
            )
        if not capture_ok(board, san, move):
            return f"move {j + 1} ({san}) should be written {board.san(move)}"
        board.push(move)
    return "illegal path"
