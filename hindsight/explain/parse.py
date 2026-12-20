"""Builds the explanation from the model's JSON and the facts code fixes."""

import json
import re

from pydantic import ValidationError

from hindsight.analysis.game import Game
from hindsight.config import Config
from hindsight.explain.contract import By, Draft, Explanation
from hindsight.explain.loop import ParseError, Parser

FENCE = re.compile(r"^```(?:json)?\s*\n?(.*?)\n?```$", re.DOTALL)


def where(loc: tuple[int | str, ...]) -> str:
    """A validation error location as sections[0].blocks[1].text."""
    out = ""
    for part in loc:
        out += (
            f"[{part}]" if isinstance(part, int) else f".{part}" if out else str(part)
        )
    return out or "the answer"


def messages(error: ValidationError) -> list[str]:
    """One actionable line per validation error."""
    out = []
    for e in error.errors():
        at = where(e["loc"])
        if e["type"] == "extra_forbidden" and len(e["loc"]) == 1:
            out.append(
                f'unknown top-level field {at!r}: output only "sections" (the other fields are set by code)'
            )
        elif e["type"] == "model_type" and not e["loc"]:
            out.append('the answer is not a JSON object; want {"sections": [...]}')
        else:
            got = json.dumps(e["input"])[:60] if e["type"] != "missing" else "missing"
            out.append(f"{at}: {e['msg']} (got {got})")
    return out


class ExplainParser(Parser):
    """Parses an explanation of the move at one ply of a game."""

    def __init__(self, game: Game, ply: int, config: Config) -> None:
        self.game = game
        self.ply = ply
        self.config = config

    async def parse(self, output: str) -> Explanation:
        """Validate the model's sections, then add the fields code fixes."""
        text = output.strip()
        m = FENCE.match(text)
        try:
            data = json.loads(m.group(1) if m else text)
        except (ValueError, RecursionError) as e:
            raise ParseError(
                [
                    f"the answer is not valid JSON ({e}); answer with exactly one JSON object and nothing else"
                ]
            ) from e
        try:
            draft = Draft.model_validate(data)
        except ValidationError as e:
            raise ParseError(messages(e)) from e

        game, ply, config = self.game, self.ply, self.config
        san = game.played(ply)
        return Explanation(
            id=f"{game.id}:{ply}:{san}",
            game=game.id,
            ply=ply,
            move=san,
            side=game.mover(ply),
            sections=draft.sections,
            by=By(
                model=config.llm.model, engine="stockfish", depth=config.engine.depth
            ),
        )
