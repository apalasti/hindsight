"""Tool: Stockfish lines after a path."""

from collections.abc import Callable

from hindsight.explain import prompt
from hindsight.explain.config import Config
from hindsight.explain.engine import Engine
from hindsight.explain.game import Game, IllegalPathError


def make_engine_line(
    game: Game, engine: Engine, ply: int, config: Config
) -> Callable[[list[str]], str]:
    """Build the engine_line tool."""

    def engine_line(path: list[str]) -> str:
        """Stockfish's top lines at the end of a path of SAN moves.

        Args:
            path: SAN moves played from the explanation's position (the position before the move explained),
                e.g. ["b5", "Bb3"]; [] means the position itself.
        """
        try:
            board = game.play(ply, path)
        except IllegalPathError as e:
            return f"error: {e}"
        where = " ".join(path) if path else "the explanation's position"
        head = f"After {where} ({'White' if board.turn else 'Black'} to move), Stockfish depth {engine.depth}, score from White's view:"
        return "\n".join([head, *prompt.engine_lines(engine, board, config)])

    return engine_line
