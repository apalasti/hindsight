"""Explain one chess move with a model and tools."""

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class ExplainSettings:
    attempts: int = 4
    max_tool_calls: int = 24
    trace_dir: Path = Path("data/explain/traces")
