import json
import logging
import shutil
from pathlib import Path

import pytest
from pydantic_ai.messages import ModelMessage, ModelResponse, TextPart, ToolCallPart
from pydantic_ai.models.function import AgentInfo, FunctionModel

import hindsight.explain.__main__ as cli
from hindsight.explain import run

PGN = Path(__file__).resolve().parents[2] / "data/explain/games/186802833334.pgn"
STOCKFISH = shutil.which("stockfish")

pytestmark = pytest.mark.skipif(not PGN.exists(), reason="test game missing")

OUTPUT = {
    "sections": [
        {
            "id": "played",
            "heading": "What you played: [7...b5](move:b5)",
            "blocks": [
                {
                    "type": "text",
                    "text": "[7...b5](move:b5) attacks the [c4](sq:c4) bishop.",
                },
                {
                    "type": "line",
                    "id": "game",
                    "label": "The game",
                    "moves": [{"san": "b5"}, {"san": "Bb3"}],
                },
            ],
        },
        {
            "id": "best",
            "heading": "Better: [7...g5](move:g5)",
            "blocks": [
                {"type": "text", "text": "[7...g5](move:g5) hits the bishop."},
                {
                    "type": "line",
                    "id": "best",
                    "label": "Best",
                    "moves": [{"san": "g5"}],
                },
            ],
        },
    ],
}


def test_stockfish_start_failure_exits_2(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture,
    caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setenv("OLLAMA_API_KEY", "test-key")
    monkeypatch.setenv("HINDSIGHT_EXPLAIN_PLAYER", "palastiandras")
    monkeypatch.setenv(
        "HINDSIGHT_EXPLAIN_STOCKFISH", str(tmp_path / "no-such-stockfish")
    )
    monkeypatch.setenv("HINDSIGHT_EXPLAIN_ENGINE_CACHE", str(tmp_path / "cache.json"))
    assert cli.main([str(PGN), "7"]) == 2
    out, logs = capsys.readouterr().out, caplog.text
    assert out == ""
    assert "cannot start stockfish" in logs
    assert "Traceback" not in logs


def test_plain_number_without_player_exits_2(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture,
    caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setenv("OLLAMA_API_KEY", "test-key")
    assert cli.main([str(PGN), "7"]) == 2
    out, logs = capsys.readouterr().out, caplog.text
    assert out == ""
    assert "no player set" in logs


def test_missing_key_exits_2(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture,
    caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setenv("HINDSIGHT_EXPLAIN_PLAYER", "palastiandras")
    assert cli.main([str(PGN), "7"]) == 2
    out, logs = capsys.readouterr().out, caplog.text
    assert out == ""
    assert "OLLAMA_API_KEY" in logs


def test_bad_config_exits_2(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    config = tmp_path / "c.json"
    config.write_text(json.dumps({"colour": "black"}))
    monkeypatch.setenv("OLLAMA_API_KEY", "test-key")
    assert cli.main([str(PGN), "7", "--config", str(config)]) == 2
    assert "unknown keys colour" in caplog.text


def scripted_model(output: dict) -> FunctionModel:
    def reply(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        assert {t.name for t in info.function_tools} == {"engine_line", "board_facts"}
        if len(messages) == 1:
            return ModelResponse(parts=[ToolCallPart("board_facts", {"path": ["b5"]})])
        return ModelResponse(parts=[TextPart(json.dumps(output))])

    return FunctionModel(reply, model_name="scripted")


def run_cli(
    output: dict,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    seen: dict,
    *extra: str,
) -> int:
    def make_model(config, key):
        seen["key"] = key
        return scripted_model(output)

    monkeypatch.setattr(run, "make_model", make_model)
    monkeypatch.setenv("OLLAMA_API_KEY", "test-key")
    monkeypatch.setenv("HINDSIGHT_EXPLAIN_PLAYER", "palastiandras")
    monkeypatch.setenv("HINDSIGHT_EXPLAIN_DEPTH", "8")
    monkeypatch.setenv("HINDSIGHT_EXPLAIN_ATTEMPTS", "1")
    monkeypatch.setenv("HINDSIGHT_EXPLAIN_STOCKFISH", STOCKFISH or "stockfish")
    monkeypatch.setenv("HINDSIGHT_EXPLAIN_TRACE_DIR", str(tmp_path / "traces"))
    monkeypatch.setenv("HINDSIGHT_EXPLAIN_ENGINE_CACHE", str(tmp_path / "cache.json"))
    return cli.main([str(PGN), "7", *extra])


@pytest.mark.skipif(STOCKFISH is None, reason="stockfish missing")
def test_main_end_to_end(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture,
    caplog: pytest.LogCaptureFixture,
) -> None:
    seen = {}
    caplog.set_level(logging.INFO)
    code = run_cli(OUTPUT, tmp_path, monkeypatch, seen)

    out, logs = capsys.readouterr().out, caplog.text
    assert code == 0
    result = json.loads(out)
    assert (result["id"], result["side"], result["move"]) == (
        "186802833334:13:b5",
        "player",
        "b5",
    )
    assert list(result) == ["v", "id", "game", "ply", "move", "side", "sections", "by"]
    assert "passes the check" in logs
    assert seen["key"] == "test-key"

    assert (tmp_path / "cache.json").exists()
    files = list((tmp_path / "traces" / "186802833334" / "13").iterdir())
    assert len(files) == 1
    assert str(files[0]) in logs

    text = files[0].read_text()
    names = {json.loads(line)["name"] for line in text.splitlines()}
    assert {"explain", "attempt 1", "parse", "check"} <= names
    assert any(n.startswith("execute_tool") for n in names)
    assert "test-key" not in text
    assert "parser: hindsight.explain.parse:ExplainParser" in logs


@pytest.mark.skipif(STOCKFISH is None, reason="stockfish missing")
def test_failing_explanation_is_not_printed(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture,
    caplog: pytest.LogCaptureFixture,
) -> None:
    bad = json.loads(json.dumps(OUTPUT))
    bad["sections"][0]["blocks"][0]["text"] = "[7...b5](move:b4) is bad."
    assert run_cli(bad, tmp_path, monkeypatch, {}) == 1
    out, logs = capsys.readouterr().out, caplog.text
    assert out == ""
    assert "nothing printed" in logs
    assert "move:b4" in logs


@pytest.mark.skipif(STOCKFISH is None, reason="stockfish missing")
def test_out_writes_passing_explanation(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture,
) -> None:
    out = tmp_path / "game" / "explanations" / "13.json"
    code = run_cli(OUTPUT, tmp_path, monkeypatch, {}, "--out", str(out))

    assert code == 0
    assert capsys.readouterr().out == ""
    result = json.loads(out.read_text())
    assert result["id"] == "186802833334:13:b5"
    assert list(result) == ["v", "id", "game", "ply", "move", "side", "sections", "by"]
    assert [p.name for p in out.parent.iterdir()] == ["13.json"]


@pytest.mark.skipif(STOCKFISH is None, reason="stockfish missing")
def test_out_failing_run_keeps_old_file(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture,
) -> None:
    out = tmp_path / "out" / "13.json"
    out.parent.mkdir()
    out.write_text("old")
    bad = json.loads(json.dumps(OUTPUT))
    bad["sections"][0]["blocks"][0]["text"] = "[7...b5](move:b4) is bad."

    assert run_cli(bad, tmp_path, monkeypatch, {}, "--out", str(out)) == 1
    assert out.read_text() == "old"
    assert [p.name for p in out.parent.iterdir()] == ["13.json"]
    assert capsys.readouterr().out == ""


@pytest.mark.skipif(STOCKFISH is None, reason="stockfish missing")
def test_out_overwrites_old_file_on_pass(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    out = tmp_path / "out" / "13.json"
    out.parent.mkdir()
    out.write_text("old")

    assert run_cli(OUTPUT, tmp_path, monkeypatch, {}, "--out", str(out)) == 0
    assert json.loads(out.read_text())["id"] == "186802833334:13:b5"
    assert [p.name for p in out.parent.iterdir()] == ["13.json"]
