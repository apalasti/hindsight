"""How the loop judges an explanation."""

from abc import ABC, abstractmethod

from hindsight.explain.contract import Explanation


class Checker(ABC):
    """Checks one explanation."""

    @abstractmethod
    async def check(self, explanation: Explanation) -> list[str]:
        """Errors in the explanation; empty when it passes."""
