import json
import logging
import os
import shutil
from collections.abc import Iterator
from pathlib import Path
from typing import cast

import pytest
from pydantic_ai.messages import ModelMessage, ModelResponse, TextPart, ToolCallPart
from pydantic_ai.models.function import AgentInfo, FunctionModel

from hindsight.analysis.engine import Engine, EngineSettings
from hindsight.analysis.maia import MODEL, Maia
from hindsight.explain import ExplainSettings, prompt, setup
from hindsight.explain.setup import SetupError
from hindsight.llm import LlmSettings
from scripts import evaluate
from tests.configs import make_config
from tests.explain.test_cli import OUTPUT, PGN, user_texts

STOCKFISH = shutil.which("stockfish")
GAME = "186802833334"

pytestmark = pytest.mark.skipif(not PGN.exists(), reason="test game missing")

MLFLOW_ENV = (
    "MLFLOW_TRACE_PROPAGATE_TO_OTEL_CONTEXT",
    "MLFLOW_GENAI_EVAL_SKIP_TRACE_VALIDATION",
    "MLFLOW_GENAI_EVAL_MAX_WORKERS",
    "MLFLOW_DISABLE_TELEMETRY",
    "MLFLOW_DISABLE_AGENT_HINT",
)


@pytest.fixture
def games(tmp_path: Path) -> Path:
    folder = tmp_path / "games" / GAME
    folder.mkdir(parents=True)
    shutil.copy(PGN, folder / "game.pgn")
    return tmp_path / "games"


def move_list(tmp_path: Path, entries: object) -> Path:
    path = tmp_path / "moves.json"
    path.write_text(json.dumps(entries))
    return path


@pytest.mark.parametrize(
    ("entries", "message"),
    [
        ({"game": GAME, "ply": 13}, "moves.json"),
        ([{"game": GAME}], "moves.json"),
        ([], "no moves"),
        ([{"game": "123", "ply": 1}], "no game file"),
        ([{"game": GAME, "ply": 999}], "has no ply 999"),
        ([{"game": GAME, "ply": -1}], "has no ply -1"),
        ([{"game": GAME, "ply": 13}] * 2, "twice"),
    ],
)
def test_bad_move_list(
    tmp_path: Path, games: Path, entries: object, message: str
) -> None:
    with pytest.raises(SetupError, match=message) as error:
        evaluate.read_moves(move_list(tmp_path, entries), games, "palastiandras")
    assert "\n" not in str(error.value)


def test_unreadable_move_list(tmp_path: Path, games: Path) -> None:
    with pytest.raises(SetupError, match=r"none\.json"):
        evaluate.read_moves(tmp_path / "none.json", games, "palastiandras")


@pytest.fixture
def cli_env(tmp_path: Path, games: Path, monkeypatch: pytest.MonkeyPatch) -> list[str]:
    for name in list(os.environ):
        if name.startswith("HINDSIGHT_"):
            monkeypatch.delenv(name)
    config = tmp_path / "config.json"
    config.write_text(
        json.dumps(
            {
                "player": "palastiandras",
                "games": str(games),
                "llm": {"model": "m", "base_url": "http://127.0.0.1:9/v1"},
            }
        )
    )
    monkeypatch.setenv("HINDSIGHT_CONFIG", str(config))
    moves = move_list(tmp_path, [{"game": GAME, "ply": 13}])
    return ["name", "--moves", str(moves), "--url", "http://127.0.0.1:9"]


def test_no_server_exits_2(
    cli_env: list[str], caplog: pytest.LogCaptureFixture
) -> None:
    assert evaluate.main(cli_env) == 2
    assert "MLflow does not answer at http://127.0.0.1:9" in caplog.text


def test_bad_config_exits_2(
    cli_env: list[str],
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setenv("HINDSIGHT_NOPE", "1")
    assert evaluate.main(cli_env) == 2
    assert "unknown env HINDSIGHT_NOPE" in caplog.text


@pytest.mark.parametrize(
    ("env", "message"),
    [
        ({}, "HINDSIGHT_LLM_API_KEY is not set"),
        (
            {"HINDSIGHT_LLM_API_KEY": "k", "HINDSIGHT_ENGINE_STOCKFISH": "/no/such"},
            "cannot start stockfish",
        ),
    ],
)
def test_setup_error_exits_2(
    cli_env: list[str],
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    env: dict[str, str],
    message: str,
) -> None:
    monkeypatch.setattr(evaluate, "check_server", lambda _: None)
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    assert evaluate.main(cli_env) == 2
    assert message in caplog.text


@pytest.fixture
def mlflow_uri(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    for name in MLFLOW_ENV:
        monkeypatch.setenv(name, "1")
    monkeypatch.delenv("MLFLOW_TRACKING_URI", raising=False)
    monkeypatch.delenv("MLFLOW_EXPERIMENT_ID", raising=False)
    monkeypatch.chdir(tmp_path)
    mlflow = pytest.importorskip("mlflow")
    fluent = pytest.importorskip("mlflow.tracking.fluent")
    yield f"sqlite:///{tmp_path / 'mlflow.db'}"
    mlflow.tracing.reset()
    mlflow.set_tracking_uri(None)  # ty: ignore[invalid-argument-type]
    # set_experiment also remembers the id in this module and in the environment
    monkeypatch.setattr(fluent, "_active_experiment_id", None)
    os.environ.pop("MLFLOW_EXPERIMENT_ID", None)


def reply(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
    if "7...b5" not in user_texts(messages)[0]:
        return ModelResponse(parts=[TextPart("not json")])
    if not any(isinstance(m, ModelResponse) for m in messages):
        return ModelResponse(parts=[ToolCallPart("view_board", {"path": []})])
    return ModelResponse(parts=[TextPart(json.dumps(OUTPUT))])


@pytest.mark.skipif(
    STOCKFISH is None or not MODEL.exists(), reason="stockfish or maia missing"
)
def test_evaluation_run(
    tmp_path: Path,
    games: Path,
    mlflow_uri: str,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    import mlflow
    from mlflow.utils.autologging_utils import autologging_is_disabled

    caplog.set_level(logging.WARNING)
    path = move_list(tmp_path, [{"game": GAME, "ply": p} for p in (13, 15, 17)])
    config = make_config(
        games=games,
        engine=EngineSettings(
            stockfish=STOCKFISH or "stockfish", depth=8, cache=tmp_path / "cache.json"
        ),
        explain=ExplainSettings(attempts=2),
    )
    moves = evaluate.read_moves(path, games, config.player)

    autolog_off: set[bool] = set()

    def make_model(settings: LlmSettings, key: str) -> FunctionModel:
        autolog_off.update(
            autologging_is_disabled(name) for name in ("openai", "pydantic_ai")
        )
        return FunctionModel(reply, model_name="scripted")

    monkeypatch.setattr(setup, "make_model", make_model)
    scripted = LlmSettings(model="scripted", base_url="http://x/v1", api_key="k")
    config = config.model_copy(update={"llm": scripted})
    with Engine(config.engine) as engine:
        experiment, parsed = evaluate.evaluate(
            "first",
            moves,
            path,
            config,
            engine,
            cast(Maia, None),
            mlflow_uri,
            3,
        )

    assert parsed == 1
    assert autolog_off == {True}
    (run,) = mlflow.search_runs([experiment], output_format="list")
    assert run.info.run_name == "first"
    assert run.data.params == {
        "model": "scripted",
        "depth": "8",
        "attempts": "2",
        "moves": "moves.json",
    }
    assert run.data.metrics["parses/mean"] == pytest.approx(1 / 3)
    assert run.data.metrics["words/mean"] == 9
    artifact = mlflow.artifacts.load_text(f"runs:/{run.info.run_id}/instructions.txt")
    assert artifact == prompt.instructions()

    traces = mlflow.search_traces(locations=[experiment], return_type="list")
    assert len(traces) == 3
    for trace in traces:
        spans = {s.span_id: s for s in trace.data.spans}
        (root,) = [s for s in spans.values() if s.parent_id is None]
        assert root.name == "explanation"
        session = trace.info.trace_metadata["mlflow.trace.session"]
        assert session == f"{GAME}:{root.inputs['ply']}"
        assert all(s.parent_id in spans for s in spans.values() if s is not root)
        ops = [s.get_attribute("gen_ai.operation.name") for s in spans.values()]
        good = root.inputs["ply"] == 13
        assert [s.name for s in spans.values()].count("explain") == 1
        assert ops.count("chat") == 2
        assert ops.count("execute_tool") == int(good)
        assert sum(s.span_type == "TOOL" for s in spans.values()) <= int(good)
        assert sum("view_board" in s.name for s in spans.values()) == int(good)
        chats = [
            s
            for s in spans.values()
            if s.get_attribute("gen_ai.operation.name") == "chat"
        ]
        for span in (root, *chats):
            messages = span.get_attribute("mlflow.chat.messages")
            assert [m["role"] for m in messages][:2] == ["system", "user"]
        values = {a.name: a.value for a in trace.info.assessments}
        assert values["parses"] is good
        assert values["tool_calls"] == int(good)
        assert values.get("words") == (9 if good else None)
        assert not [a for a in trace.info.assessments if a.error]
        assert ("errors" in root.outputs) is not good
    assert not list(tmp_path.rglob("*.jsonl"))
