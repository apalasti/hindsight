"""What the loop says to the model."""

from abc import ABC, abstractmethod


class Prompter(ABC):
    """The system prompt, the first task and the fix message."""

    @abstractmethod
    async def system(self) -> str:
        """Instructions that hold for every attempt."""

    @abstractmethod
    async def task(self) -> str:
        """The first user message."""

    @abstractmethod
    async def fix(self, errors: list[str]) -> str:
        """The user message that sends check errors back."""
