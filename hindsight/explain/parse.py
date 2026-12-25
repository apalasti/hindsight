"""Validates the model's answer into a Draft."""

import json
import re

from pydantic import ValidationError
from pydantic_core import from_json

from hindsight.explain.contract import Draft


class ParseError(Exception):
    """The output does not make an explanation; errors go back to the model."""

    def __init__(self, errors: list[str]) -> None:
        super().__init__("; ".join(errors))
        self.errors = errors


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


def parse(text: str) -> Draft:
    """Validate the model's answer: fence strip, JSON, Draft."""
    text = text.strip()
    m = FENCE.match(text)
    try:
        data = from_json(m.group(1) if m else text)
    except ValueError as e:
        raise ParseError(
            [
                f"the answer is not valid JSON ({e}); answer with exactly one JSON object and nothing else"
            ]
        ) from e
    try:
        return Draft.model_validate(data)
    except ValidationError as e:
        raise ParseError(messages(e)) from e
