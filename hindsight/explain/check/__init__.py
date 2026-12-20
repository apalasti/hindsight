"""Code check of an explanation."""

import asyncio
from collections.abc import Callable

from hindsight.analysis.engine import Engine
from hindsight.analysis.game import Game
from hindsight.explain.check import engine as engine_check
from hindsight.explain.check import legal, refs
from hindsight.explain.config import Config
from hindsight.explain.contract import Explanation
from hindsight.explain.loop import Checker

Category = Callable[[Explanation, Game, Engine, Config], list[str]]


def run(
    name: str,
    category: Category,
    x: Explanation,
    game: Game,
    engine: Engine,
    config: Config,
) -> list[str]:
    """A category's errors with its prefix."""
    return [f"{name}: {e}" for e in category(x, game, engine, config)]


def categories(
    explanation: Explanation, game: Game, engine: Engine, config: Config
) -> list[str]:
    """Errors of every category, prefixed by category; engine runs only on legal lines."""
    illegal = run("legal", legal.errors, explanation, game, engine, config)
    out = illegal + run("refs", refs.errors, explanation, game, engine, config)
    if not illegal:
        out += run("engine", engine_check.errors, explanation, game, engine, config)
    return out


class ExplainChecker(Checker):
    """Checks an explanation of the move at one ply of a game."""

    def __init__(self, game: Game, engine: Engine, ply: int, config: Config) -> None:
        self.game = game
        self.engine = engine
        self.ply = ply
        self.config = config

    async def check(self, explanation: Explanation) -> list[str]:
        """Run all categories and return their errors, prefixed by category."""
        return await asyncio.to_thread(
            categories, explanation, self.game, self.engine, self.config
        )
