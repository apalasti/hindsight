"""Settings for the explain loop."""

import json
import os
import types
import typing
from dataclasses import dataclass, fields
from pathlib import Path
from typing import Any, Self

from hindsight.analysis.engine import EngineSettings

ENV_PREFIX = "HINDSIGHT_EXPLAIN_"
DEFAULT_PATH = "config/explain.json"
POSITIVE = ("attempts", "tool_calls_limit", "depth", "top_lines", "line_plies")


class ConfigError(Exception):
    """Raised for unknown keys, bad casts, values out of range or an unreadable config file."""


@dataclass(frozen=True)
class Config:
    """All settings, with defaults."""

    base_url: str = "https://ollama.com/v1"
    model: str = "deepseek-v4.1-flash"
    reasoning_effort: str = "high"
    max_tokens: int = 32000
    timeout: int = 900
    attempts: int = 4
    tool_calls_limit: int = 24
    stockfish: str = "stockfish"
    depth: int = 18
    threads: int = 2
    top_lines: int = 3
    line_plies: int = 10
    tol: float = 13.5
    player: str | None = None
    audience: str = "a club player, about 1500 rapid"
    trace_dir: str = "data/explain/traces"
    engine_cache: str = "data/explain/engine-cache.json"

    def engine_settings(self) -> EngineSettings:
        return EngineSettings(
            self.stockfish, self.depth, self.threads, Path(self.engine_cache)
        )

    @classmethod
    def load(cls, path: str | None, default: str | None = None) -> Self:
        """Merge defaults, the JSON file and HINDSIGHT_EXPLAIN_* env vars.

        The file is `path`, else env HINDSIGHT_EXPLAIN_CONFIG, else `default` when it exists.
        """
        hints = typing.get_type_hints(cls)
        kinds = {f.name: hints[f.name] for f in fields(cls)}
        values: dict[str, Any] = {}
        path = path or os.environ.get(f"{ENV_PREFIX}CONFIG") or None
        if path is None and default and Path(default).exists():
            path = default
        if path:
            data = _read(path)
            unknown = sorted(data.keys() - kinds.keys())
            if unknown:
                raise ConfigError(
                    f"config {path}: unknown keys {', '.join(unknown)}; known: {', '.join(kinds)}"
                )
            values.update(
                {k: _cast(k, v, kinds[k], f"config {path}") for k, v in data.items()}
            )
        for name, kind in kinds.items():
            env = f"{ENV_PREFIX}{name.upper()}"
            if env in os.environ:
                values[name] = _cast(name, os.environ[env], kind, f"env {env}")

        config = cls(**values)
        for name in POSITIVE:
            if getattr(config, name) < 1:
                raise ConfigError(f"{name} is {getattr(config, name)}, want at least 1")
        return config


def _cast(name: str, value: Any, kind: Any, source: str) -> Any:
    optional = isinstance(kind, types.UnionType) and type(None) in typing.get_args(kind)
    base = (
        next((a for a in typing.get_args(kind) if a is not type(None)), kind)
        if optional
        else kind
    )
    bad = ConfigError(
        f"{source}: {name} is {value!r}, want {getattr(base, '__name__', base)}{' or null' if optional else ''}"
    )

    if value is None:
        if optional:
            return None
        raise bad
    if isinstance(value, str):
        if optional and value.strip().lower() in ("", "none", "null"):
            return None
        if base is str:
            return value
        try:
            return base(value.strip())
        except ValueError:
            raise bad from None
    if isinstance(value, bool):
        raise bad
    if base is float and isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, base):
        return value
    raise bad


def _read(path: str) -> dict[str, Any]:
    try:
        data = json.loads(Path(path).read_text())
    except (OSError, ValueError) as e:
        raise ConfigError(f"cannot read config {path}: {e}") from None
    if not isinstance(data, dict):
        raise ConfigError(f"config {path} is not a JSON object")
    return data
