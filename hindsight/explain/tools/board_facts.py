"""Tool: board facts after a path."""

from collections.abc import Callable

from hindsight.analysis.game import Game, IllegalPathError, San
from hindsight.explain import prompt
from hindsight.explain.facts import facts


def make_board_facts(game: Game, ply: int) -> Callable[[list[str]], str]:
    """Build the board_facts tool."""

    def board_facts(path: list[str]) -> str:
        """Board facts at the end of a path of SAN moves: material, attacked, undefended and pinned pieces, kings, checks and captures.

        Args:
            path: SAN moves played from the explanation's position (the position before the move explained),
                e.g. ["b5", "Bb3"]; [] means the position itself.
        """
        try:
            board = game.at(ply, [San(s) for s in path])
        except IllegalPathError as e:
            return f"error: {e}"
        where = " ".join(path) if path else "the explanation's position"
        return (
            f"After {where}:\nFEN: {board.fen()}\n{prompt.render_facts(facts(board))}"
        )

    return board_facts
