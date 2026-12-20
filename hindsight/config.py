"""The only code that reads config: defaults, a JSON file and HINDSIGHT_* env vars."""

import dataclasses
import json
import os
import types
import typing
from dataclasses import dataclass, fields
from pathlib import Path
from typing import Any, Self

from hindsight.analysis.engine import EngineSettings
from hindsight.explain import ExplainSettings
from hindsight.llm import LlmSettings

ENV_PREFIX = "HINDSIGHT_"
DEFAULT_PATH = Path(__file__).resolve().parents[1] / "config" / "hindsight.json"


class ConfigError(Exception):
    """Raised for unknown keys, bad casts, values out of range or an unreadable config file."""


@dataclass(frozen=True)
class _App:
    player: str | None = None
    games: Path = Path("data/games")


SECTIONS: dict[str, type] = {
    "engine": EngineSettings,
    "llm": LlmSettings,
    "explain": ExplainSettings,
}
POSITIVE = (("engine", "depth"), ("explain", "attempts"), ("explain", "max_tool_calls"))
KNOWN_ENV = {f"{ENV_PREFIX}CONFIG"} | {
    f"{ENV_PREFIX}{f.name.upper()}" for f in fields(_App)
}
KNOWN_ENV |= {
    f"{ENV_PREFIX}{name.upper()}_{f.name.upper()}"
    for name, cls in SECTIONS.items()
    for f in fields(cls)
}


@dataclass(frozen=True)
class Config:
    """All settings: the top-level ones and one section per package."""

    player: str | None
    games: Path
    engine: EngineSettings
    llm: LlmSettings
    explain: ExplainSettings

    @classmethod
    def load(cls, path: str | None = None) -> Self:
        """Merge defaults, the JSON file and HINDSIGHT_* env vars.

        The file is `path`, else env HINDSIGHT_CONFIG, else DEFAULT_PATH when it exists.
        """
        path = path or os.environ.get(f"{ENV_PREFIX}CONFIG") or None
        if path is None and DEFAULT_PATH.exists():
            path = str(DEFAULT_PATH)
        data = _read(path) if path else {}

        stale = sorted(
            n for n in os.environ if n.startswith(ENV_PREFIX) and n not in KNOWN_ENV
        )
        if stale:
            raise ConfigError(
                f"unknown env {', '.join(stale)}; known: {', '.join(sorted(KNOWN_ENV))}"
            )

        top = {f.name for f in fields(_App)}
        unknown = sorted(data.keys() - top - SECTIONS.keys())
        if unknown:
            raise ConfigError(
                f"config {path}: unknown keys {', '.join(unknown)}; "
                f"known: {', '.join([*top, *SECTIONS])}"
            )

        app = _merge(_App, "", {k: data[k] for k in top & data.keys()}, path)
        sections: dict[str, Any] = {}
        for name, settings in SECTIONS.items():
            raw = data.get(name, {})
            if not isinstance(raw, dict):
                raise ConfigError(f"config {path}: {name} is {raw!r}, want an object")
            sections[name] = _merge(settings, name, raw, path)

        config = cls(app.player, app.games, **sections)
        for name, key in POSITIVE:
            value = getattr(getattr(config, name), key)
            if value < 1:
                raise ConfigError(f"{name}.{key} is {value}, want at least 1")
        return config


def _merge(settings: type, section: str, raw: dict[str, Any], path: str | None) -> Any:
    hints = typing.get_type_hints(settings)
    names = {f.name: f for f in fields(settings)}
    unknown = sorted(raw.keys() - names.keys())
    if unknown:
        label = ", ".join(f"{section}.{k}" for k in unknown)
        raise ConfigError(
            f"config {path}: unknown keys {label}; known: {', '.join(names)}"
        )
    values: dict[str, Any] = {}
    for name, field in names.items():
        label = f"{section}.{name}" if section else name
        env = f"{ENV_PREFIX}{f'{section}_' if section else ''}{name}".upper()
        if env in os.environ:
            values[name] = _cast(label, os.environ[env], hints[name], f"env {env}")
        elif name in raw:
            values[name] = _cast(label, raw[name], hints[name], f"config {path}")
        elif (
            field.default is dataclasses.MISSING
            and field.default_factory is dataclasses.MISSING
        ):
            raise ConfigError(f"{label} is missing; set it in the config file or {env}")
    return settings(**values)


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
