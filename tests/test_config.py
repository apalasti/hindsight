import json
import os
import traceback
from pathlib import Path
from typing import Any

import pytest

from hindsight.analysis.engine import EngineSettings
from hindsight.config import Config, ConfigError
from hindsight.explain import ExplainSettings
from hindsight.llm import LlmSettings

LLM = {"model": "m", "base_url": "http://x/v1"}


@pytest.fixture(autouse=True)
def clean_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.chdir(tmp_path)
    for name in list(os.environ):
        if name.startswith("HINDSIGHT_"):
            monkeypatch.delenv(name)


def write(tmp_path: Path, data: Any, name: str = "c.json") -> str:
    path = tmp_path / name
    path.write_text(json.dumps(data))
    return str(path)


def test_defaults(tmp_path: Path) -> None:
    config = Config.load(write(tmp_path, {"llm": LLM}))
    assert config.player is None
    assert config.games == Path("data/games")
    assert config.traces == Path("data/explain/traces")
    assert config.llm.api_key is None
    assert config.engine == EngineSettings()
    assert config.explain == ExplainSettings()
    assert config.llm == LlmSettings(model="m", base_url="http://x/v1")


def test_json_file_sets_values_in_every_section(tmp_path: Path) -> None:
    config = Config.load(
        write(
            tmp_path,
            {
                "player": "me",
                "games": "g",
                "engine": {"depth": 9, "cache": "c.json"},
                "llm": {**LLM, "timeout": 5},
                "explain": {"attempts": 2},
            },
        )
    )
    assert config.player == "me"
    assert config.games == Path("g")
    assert config.engine == EngineSettings(depth=9, cache=Path("c.json"))
    assert config.llm == LlmSettings(model="m", base_url="http://x/v1", timeout=5)
    assert config.explain == ExplainSettings(attempts=2)


def test_env_config_is_used_without_a_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(
        "HINDSIGHT_CONFIG", write(tmp_path, {"player": "env", "llm": LLM})
    )
    assert Config.load().player == "env"


def test_path_argument_beats_env_config(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(
        "HINDSIGHT_CONFIG", write(tmp_path, {"player": "env", "llm": LLM}, "e.json")
    )
    assert Config.load(write(tmp_path, {"player": "arg", "llm": LLM})).player == "arg"


def test_default_path_is_found_from_any_cwd() -> None:
    config = Config.load()
    assert config.player == "palastiandras"
    assert config.llm.model == "deepseek-v4.1-flash"


def test_section_env_vars_beat_json(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HINDSIGHT_ENGINE_DEPTH", "7")
    monkeypatch.setenv("HINDSIGHT_LLM_MODEL", "other")
    monkeypatch.setenv("HINDSIGHT_EXPLAIN_MAX_TOOL_CALLS", "3")
    monkeypatch.setenv("HINDSIGHT_ENGINE_CACHE", "x/c.json")
    config = Config.load(write(tmp_path, {"engine": {"depth": 9}, "llm": LLM}))
    assert config.engine.depth == 7
    assert config.engine.cache == Path("x/c.json")
    assert config.llm.model == "other"
    assert config.explain.max_tool_calls == 3


def test_top_level_env_vars(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = write(tmp_path, {"player": "json", "llm": LLM})
    monkeypatch.setenv("HINDSIGHT_PLAYER", "env")
    monkeypatch.setenv("HINDSIGHT_GAMES", "x")
    monkeypatch.setenv("HINDSIGHT_TRACES", "t")
    config = Config.load(path)
    assert config.player == "env"
    assert config.games == Path("x")
    assert config.traces == Path("t")
    for value in ("", "none", "NULL"):
        monkeypatch.setenv("HINDSIGHT_PLAYER", value)
        assert Config.load(path).player is None


def test_llm_section_is_required(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match=r"llm\.model"):
        Config.load(write(tmp_path, {}))


def test_llm_base_url_is_required(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match=r"llm\.base_url"):
        Config.load(write(tmp_path, {"llm": {"model": "m"}}))


def test_llm_fields_can_come_from_env(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HINDSIGHT_LLM_MODEL", "m")
    monkeypatch.setenv("HINDSIGHT_LLM_BASE_URL", "http://x/v1")
    assert Config.load(write(tmp_path, {})).llm == LlmSettings(
        model="m", base_url="http://x/v1"
    )


@pytest.mark.parametrize(
    ("data", "match"),
    [
        ({"colour": 1}, "unknown keys colour"),
        ({"llm": {**LLM, "colour": 1}}, r"unknown keys llm\.colour"),
        ({"model": "m"}, "unknown keys model"),
        ({"engine": 3}, "engine is 3, want an object"),
    ],
)
def test_unknown_keys_fail(tmp_path: Path, data: dict, match: str) -> None:
    data = {"llm": LLM, **data} if "llm" not in data else data
    with pytest.raises(ConfigError, match=match):
        Config.load(write(tmp_path, data))


def test_stale_env_name_fails(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HINDSIGHT_EXPLAIN_PLAYER", "me")
    with pytest.raises(ConfigError, match="HINDSIGHT_EXPLAIN_PLAYER"):
        Config.load(write(tmp_path, {"llm": LLM}))


@pytest.mark.parametrize(
    ("section", "key", "value"),
    [
        ("explain", "attempts", "many"),
        ("explain", "attempts", 2.5),
        ("engine", "depth", None),
        ("llm", "model", 3),
        (None, "games", 3),
    ],
)
def test_bad_casts_fail(
    tmp_path: Path, section: str | None, key: str, value: Any
) -> None:
    data: dict[str, Any] = {"llm": dict(LLM)}
    if section is None:
        data[key] = value
    else:
        data.setdefault(section, {})[key] = value
    with pytest.raises(ConfigError, match=key):
        Config.load(write(tmp_path, data))


def test_bad_env_cast_names_the_variable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HINDSIGHT_ENGINE_DEPTH", "deep")
    with pytest.raises(ConfigError, match="HINDSIGHT_ENGINE_DEPTH"):
        Config.load(write(tmp_path, {"llm": LLM}))


@pytest.mark.parametrize("value", [0, -1])
@pytest.mark.parametrize(
    ("section", "key"),
    [("engine", "depth"), ("explain", "attempts"), ("explain", "max_tool_calls")],
)
def test_at_least_one(tmp_path: Path, section: str, key: str, value: int) -> None:
    data = {"llm": LLM, section: {key: value}}
    with pytest.raises(
        ConfigError, match=rf"{section}\.{key} is {value}, want at least 1"
    ):
        Config.load(write(tmp_path, data))


def test_at_least_one_applies_to_env(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HINDSIGHT_EXPLAIN_ATTEMPTS", "0")
    with pytest.raises(ConfigError, match="want at least 1"):
        Config.load(write(tmp_path, {"llm": LLM}))


def test_missing_explicit_path_fails(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="cannot read"):
        Config.load(str(tmp_path / "nope.json"))


def test_non_object_file_fails(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="not a JSON object"):
        Config.load(write(tmp_path, [1]))


KEY = "sk-very-secret"


@pytest.mark.parametrize("from_env", [False, True])
def test_loaded_config_does_not_show_the_key(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, from_env: bool
) -> None:
    llm = LLM if from_env else {**LLM, "api_key": KEY}
    if from_env:
        monkeypatch.setenv("HINDSIGHT_LLM_API_KEY", KEY)
    config = Config.load(write(tmp_path, {"llm": llm}))
    assert config.llm.api_key is not None
    assert config.llm.api_key.get_secret_value() == KEY
    assert KEY not in f"{config} {config!r} {config.model_dump()}"


@pytest.mark.parametrize(
    "data",
    [
        {"llm": {"api_key": KEY}},
        {"llm": {**LLM, "api_key": KEY, "timeout": "x"}},
        {"llm": {**LLM, "api_key": KEY, "colour": 1}},
        {"llm": {**LLM, "api_key": [KEY]}},
        {"llm": [{"api_key": KEY}]},
        {"llm": KEY},
        {"llm": {**LLM, "api_key": KEY}, "engine": {"depth": 0}},
    ],
)
def test_errors_do_not_leak_the_key(tmp_path: Path, data: dict) -> None:
    with pytest.raises(ConfigError) as error:
        Config.load(write(tmp_path, data))
    assert KEY not in "".join(traceback.format_exception(error.value))


def test_private_keys_are_unknown(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="unknown keys _env_prefix"):
        Config.load(write(tmp_path, {"_env_prefix": "X_", "llm": LLM}))
