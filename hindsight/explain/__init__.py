"""Explain one chess move with a model and tools."""

from pydantic import BaseModel, ConfigDict, Field


class ExplainSettings(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    attempts: int = Field(4, ge=1)
    max_tool_calls: int = Field(24, ge=1)
