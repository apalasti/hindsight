"""How the loop turns a model output into an explanation."""

from abc import ABC, abstractmethod

from hindsight.explain.contract import Explanation


class ParseError(Exception):
    """The output does not make an explanation; errors go back to the model."""

    def __init__(self, errors: list[str]) -> None:
        super().__init__("; ".join(errors))
        self.errors = errors


class Parser(ABC):
    """Builds the explanation from one model output."""

    @abstractmethod
    async def parse(self, output: str) -> Explanation:
        """The explanation in the output; raises ParseError."""
