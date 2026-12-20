import json
from pathlib import Path

import pytest

from hindsight.analysis.engine import EngineSettings
from hindsight.explain.config import Config, ConfigError


def write(tmp_path: Path, data: dict) -> str:
    path = tmp_path / "explain.json"
    path.write_text(json.dumps(data))
    return str(path)


def test_defaults() -> None:
    assert Config.load(None) == Config()
    assert Config.load(None).player is None


def test_default_file_used_when_no_path_given(tmp_path: Path) -> None:
    default = write(tmp_path, {"player": "me"})
    assert Config.load(None, default).player == "me"
    assert Config.load(None, str(tmp_path / "missing.json")) == Config()


def test_path_and_env_beat_default_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    default = write(tmp_path, {"player": "me"})
    other = tmp_path / "other.json"
    other.write_text(json.dumps({"player": "you"}))
    assert Config.load(str(other), default).player == "you"
    monkeypatch.setenv("HINDSIGHT_EXPLAIN_CONFIG", str(other))
    assert Config.load(None, default).player == "you"


def test_json_overrides_defaults(tmp_path: Path) -> None:
    config = Config.load(
        write(tmp_path, {"attempts": 4, "player": "me", "tol": 8, "model": "m"})
    )
    assert (config.attempts, config.player, config.tol, config.model) == (
        4,
        "me",
        8.0,
        "m",
    )
    assert config.depth == Config().depth


def test_env_config_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HINDSIGHT_EXPLAIN_CONFIG", write(tmp_path, {"depth": 9}))
    assert Config.load(None).depth == 9


def test_argument_path_beats_env_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    other = tmp_path / "other.json"
    other.write_text(json.dumps({"depth": 7}))
    monkeypatch.setenv("HINDSIGHT_EXPLAIN_CONFIG", str(other))
    assert Config.load(write(tmp_path, {"depth": 9})).depth == 9


def test_env_field_beats_json(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HINDSIGHT_EXPLAIN_ATTEMPTS", "1")
    monkeypatch.setenv("HINDSIGHT_EXPLAIN_TOL", "7.5")
    config = Config.load(write(tmp_path, {"attempts": 4, "player": "me"}))
    assert config.attempts == 1
    assert config.tol == 7.5
    assert config.player == "me"


def test_audience_from_json_and_env(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert "1500" in Config().audience
    path = write(tmp_path, {"audience": "a beginner"})
    assert Config.load(path).audience == "a beginner"
    monkeypatch.setenv("HINDSIGHT_EXPLAIN_AUDIENCE", "a titled player")
    assert Config.load(path).audience == "a titled player"


def test_env_player_none(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HINDSIGHT_EXPLAIN_PLAYER", "none")
    assert Config.load(write(tmp_path, {"player": "me"})).player is None


def test_unknown_key(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="unknown keys colour"):
        Config.load(write(tmp_path, {"colour": "black"}))


@pytest.mark.parametrize(
    "data",
    [
        {"attempts": "many"},
        {"attempts": 2.5},
        {"tol": True},
        {"model": 3},
        {"depth": None},
    ],
)
def test_bad_json_cast(tmp_path: Path, data: dict) -> None:
    with pytest.raises(ConfigError):
        Config.load(write(tmp_path, data))


@pytest.mark.parametrize("name", ["attempts", "tool_calls_limit", "depth"])
@pytest.mark.parametrize("value", [0, -1])
def test_counts_below_one_rejected(tmp_path: Path, name: str, value: int) -> None:
    with pytest.raises(ConfigError, match=f"{name} is {value}, want at least 1"):
        Config.load(write(tmp_path, {name: value}))


def test_env_count_below_one_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HINDSIGHT_EXPLAIN_ATTEMPTS", "0")
    with pytest.raises(ConfigError, match="attempts"):
        Config.load(None)


def test_bad_env_cast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HINDSIGHT_EXPLAIN_DEPTH", "deep")
    with pytest.raises(ConfigError, match="HINDSIGHT_EXPLAIN_DEPTH"):
        Config.load(None)


def test_unreadable_file(tmp_path: Path) -> None:
    with pytest.raises(ConfigError):
        Config.load(str(tmp_path / "missing.json"))


def test_committed_config_loads() -> None:
    path = Path(__file__).resolve().parents[2] / "config/explain.json"
    assert Config.load(str(path)).player == "palastiandras"


def test_engine_settings_default() -> None:
    assert Config().engine_settings() == EngineSettings()


def test_engine_settings_follow_the_config() -> None:
    settings = Config(depth=9, engine_cache="x.json").engine_settings()
    assert (settings.depth, settings.cache) == (9, Path("x.json"))
