"""The explain endpoint's work: run the explainer for one game move and store the result."""

from collections.abc import Callable
from pathlib import Path

from hindsight.analysis.game import Game
from hindsight.api.review import (
    check_explanation,
    explanations_folder,
    load_game,
)
from hindsight.config import Config
from hindsight.explain.contract import Explanation
from hindsight.explain.run import Outcome, SetupError, write_explanation

__all__ = [
    "ExplainFailedError",
    "ExplainFn",
    "NotAGameMoveError",
    "SetupError",
    "explain_game_move",
]

type ExplainFn = Callable[[Game, int, Config], Outcome]


class NotAGameMoveError(Exception):
    """The ply is not a move of the game."""


class ExplainFailedError(Exception):
    """No attempt gave a parsable explanation."""

    def __init__(self, errors: list[str]) -> None:
        super().__init__("no attempt gave a parsable explanation")
        self.errors = errors


def explain_game_move(
    folder: Path, id: str, ply: int, config: Config, explain: ExplainFn
) -> Explanation:
    """Explain the move at ply, write explanations/<ply>.json and return the Explanation.

    Raise BrokenFileError, NotAGameMoveError, SetupError, ExplainFailedError or MismatchError.
    """
    game, _ = load_game(folder, id, config.player)
    sans = game.sans()
    if ply not in range(len(sans)):
        raise NotAGameMoveError(f"ply {ply} is not a game move")
    outcome = explain(game, ply, config)
    explanation = outcome.explanation
    if explanation is None:
        raise ExplainFailedError(outcome.errors)
    check_explanation(explanation, id, ply, sans)
    write_explanation(explanations_folder(folder) / f"{ply}.json", explanation)
    return explanation
