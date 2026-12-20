"""The instructions, the task and the retry message for the model."""

import json

from hindsight.analysis.game import Game
from hindsight.explain.contract import Draft


def instructions() -> str:
    return (
        "You explain one move of a chess game.\n\n"
        "Answer with one JSON object that matches this JSON schema, and nothing else:\n"
        f"{json.dumps(Draft.model_json_schema(), indent=2)}\n\n"
        "You have tools. The description of each tool says what it gives."
    )


def task(game: Game, ply: int) -> str:
    mover = game.color(ply)
    player = game.player_color(game.player)

    def side(color: str) -> str:
        who = "the Player" if color == player else "the opponent"
        elo = game.elo(color)
        rating = f"rated {elo}" if elo else "rating unknown"
        return f"{color.title()}: {who}, {rating}."

    return "\n".join(
        [
            f"Move to explain: {game.move_label(ply)}, played by {mover.title()}.",
            side("white"),
            side("black"),
        ]
    )


def retry_message(errors: list[str]) -> str:
    """Message that sends every parse error back to the model."""
    return (
        "Your answer does not parse:\n- "
        + "\n- ".join(errors)
        + "\n\nReturn the whole corrected JSON object, and nothing else."
    )
