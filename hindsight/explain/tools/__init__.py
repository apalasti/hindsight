"""Model tools for one move."""

from collections.abc import Callable
from typing import Any

from hindsight.analysis.engine import Engine
from hindsight.analysis.game import Game
from hindsight.explain.config import Config
from hindsight.explain.tools.board_facts import make_board_facts
from hindsight.explain.tools.engine_line import make_engine_line


def tools(
    game: Game, engine: Engine, ply: int, config: Config
) -> list[Callable[..., Any]]:
    """The tool functions for the move at ply."""
    return [make_engine_line(game, engine, ply, config), make_board_facts(game, ply)]
