"""The only code that reads config: defaults, a JSON file and HINDSIGHT_* env vars."""

import json
import os
from pathlib import Path
from typing import Any, Self, override

from pydantic import BaseModel, Field, ValidationError, field_validator
from pydantic_core import ErrorDetails
from pydantic_settings import (
    BaseSettings,
    PydanticBaseSettingsSource,
    SettingsConfigDict,
)

from hindsight.analysis.engine import EngineSettings
from hindsight.explain import ExplainSettings
from hindsight.llm import LlmSettings

ENV_PREFIX = "HINDSIGHT_"
DEFAULT_PATH = Path(__file__).resolve().parents[1] / "config" / "hindsight.json"


class ConfigError(Exception):
    """Raised for unknown keys, bad values or an unreadable config file."""


class Config(BaseSettings):
    """All settings: the top-level ones and one section per package."""

    model_config = SettingsConfigDict(
        env_prefix=ENV_PREFIX,
        env_nested_delimiter="_",
        env_nested_max_split=1,
        frozen=True,
    )

    player: str | None = None
    games: Path = Path("data/games")
    traces: Path = Path("data/explain/traces")
    engine: EngineSettings = EngineSettings()
    # validated even when absent, so that the error names llm.model rather than llm
    llm: LlmSettings = Field(default_factory=dict, validate_default=True)
    explain: ExplainSettings = ExplainSettings()

    @field_validator("player", mode="before")
    @classmethod
    def _no_player(cls, value: Any) -> Any:
        none = isinstance(value, str) and value.strip().lower() in ("", "none", "null")
        return None if none else value

    @classmethod
    @override
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        return env_settings, init_settings

    @classmethod
    def load(cls, path: str | None = None) -> Self:
        """Merge defaults, the JSON file (path, HINDSIGHT_CONFIG or DEFAULT_PATH) and HINDSIGHT_* env vars."""
        path = path or os.environ.get(f"{ENV_PREFIX}CONFIG") or None
        if path is None and DEFAULT_PATH.exists():
            path = str(DEFAULT_PATH)
        data = _read(path) if path else {}

        # env names match in any case, so a lower-case one must not slip past this check
        stale = sorted(
            n
            for n in os.environ
            if n.upper().startswith(ENV_PREFIX) and n not in KNOWN_ENV
        )
        if stale:
            raise ConfigError(
                f"unknown env {', '.join(stale)}; known: {', '.join(sorted(KNOWN_ENV))}"
            )
        # BaseSettings takes underscore keyword arguments as its own options
        private = sorted(k for k in data if k.startswith("_"))
        if private:
            raise ConfigError(f"config {path}: unknown keys {', '.join(private)}")

        try:
            return cls(**data)
        except ValidationError as e:
            raise ConfigError(
                "; ".join(_describe(error, path) for error in e.errors())
            ) from None


def _env_names() -> set[str]:
    names = {f"{ENV_PREFIX}CONFIG"}
    for name, field in Config.model_fields.items():
        kind = field.annotation
        if isinstance(kind, type) and issubclass(kind, BaseModel):
            names |= {f"{ENV_PREFIX}{name}_{f}".upper() for f in kind.model_fields}
        else:
            names.add(f"{ENV_PREFIX}{name}".upper())
    return names


KNOWN_ENV = _env_names()


def _describe(error: ErrorDetails, path: str | None) -> str:
    loc = [str(part) for part in error["loc"]]
    name, env = ".".join(loc), ENV_PREFIX + "_".join(loc).upper()
    if error["type"] == "missing":
        return f"{name} is missing; set it in the config file or {env}"
    if error["type"] == "extra_forbidden":
        return f"config {path}: unknown keys {name}"
    source = f"env {env}" if env in os.environ else f"config {path}"
    value = repr(error["input"])
    want = error["msg"]
    if error["type"] == "model_type":
        want = "want an object"
    if error["type"] == "greater_than_equal":
        value, want = error["input"], "want at least 1"
    # a malformed llm section may hold the key too
    if loc[0] == "llm" and loc[1:2] in ([], ["api_key"]):
        value = "hidden"
    return f"{source}: {name} is {value}, {want}"


def _read(path: str) -> dict[str, Any]:
    try:
        data = json.loads(Path(path).read_text())
    except (OSError, ValueError) as e:
        raise ConfigError(f"cannot read config {path}: {e}") from None
    if not isinstance(data, dict):
        raise ConfigError(f"config {path} is not a JSON object")
    return data
