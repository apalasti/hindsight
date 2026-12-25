"""Explain one chess move with a model and tools."""

from pydantic import Field

from hindsight.settings import Int, Settings


class ExplainSettings(Settings):
    attempts: Int = Field(4, ge=1)
    max_tool_calls: Int = Field(24, ge=1)
