"""The explain endpoint's work: run the explainer for one game move and store the result."""

import os
import tempfile
from collections.abc import Callable
from pathlib import Path

from hindsight.analysis.game import Game
from hindsight.api.review import (
    check_explanation,
    explanations_folder,
    load_game,
)
from hindsight.explain import Explanation

type ExplainFn = Callable[[Game, int], Explanation]


class NotAGameMoveError(Exception):
    """The ply is not a move of the game."""


def explain_game_move(
    folder: Path, id: str, ply: int, player: str | None, explain: ExplainFn
) -> Explanation:
    """Explain the move at ply, write explanations/<ply>.json and return the Explanation.

    Raise BrokenFileError, NotAGameMoveError, ExplainFailedError or MismatchError.
    """
    game, _ = load_game(folder, id, player)
    sans = game.sans()
    if ply not in range(len(sans)):
        raise NotAGameMoveError(f"ply {ply} is not a game move")
    explanation = explain(game, ply)
    check_explanation(explanation, id, ply, sans)
    write_explanation(explanations_folder(folder) / f"{ply}.json", explanation)
    return explanation


def write_explanation(path: Path, explanation: Explanation) -> None:
    """Write the Explanation as JSON through a temp file and a rename."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    tmp_path = Path(name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as tmp:
            tmp.write(explanation.model_dump_json(indent=2) + "\n")
        tmp_path.replace(path)
    except BaseException:
        tmp_path.unlink(missing_ok=True)
        raise
