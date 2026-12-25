import json
import logging
import shutil
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

import pytest
from pydantic_ai.messages import (
    ModelMessage,
    ModelRequest,
    ModelResponse,
    SystemPromptPart,
    TextPart,
    ToolCallPart,
    ToolReturnPart,
    UserPromptPart,
)
from pydantic_ai.models.function import AgentInfo, FunctionModel

import hindsight.explain.__main__ as cli
from hindsight.analysis.game import Game
from hindsight.analysis.maia import MODEL, Maia
from hindsight.explain import prompt, setup
from hindsight.explain.contract import Draft
from hindsight.llm import LlmSettings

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
    monkeypatch.setenv("HINDSIGHT_LLM_API_KEY", "test-key")
    monkeypatch.setenv("HINDSIGHT_PLAYER", "palastiandras")
    monkeypatch.setenv(
        "HINDSIGHT_ENGINE_STOCKFISH", str(tmp_path / "no-such-stockfish")
    )
    monkeypatch.setenv("HINDSIGHT_ENGINE_CACHE", str(tmp_path / "cache.json"))
    monkeypatch.setenv("HINDSIGHT_TRACES", str(tmp_path / "traces"))
    monkeypatch.setattr(cli, "load_maia", lambda: None)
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
    monkeypatch.setenv("HINDSIGHT_LLM_API_KEY", "test-key")
    assert cli.main([str(PGN), "7"]) == 2
    out, logs = capsys.readouterr().out, caplog.text
    assert out == ""
    assert "no player set" in logs


def test_missing_key_exits_2(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture,
    caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setenv("HINDSIGHT_PLAYER", "palastiandras")
    assert cli.main([str(PGN), "7"]) == 2
    out, logs = capsys.readouterr().out, caplog.text
    assert out == ""
    assert "HINDSIGHT_LLM_API_KEY is not set" in logs


def test_empty_key_counts_as_missing(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setenv("HINDSIGHT_PLAYER", "palastiandras")
    monkeypatch.setenv("HINDSIGHT_LLM_API_KEY", "")
    assert cli.main([str(PGN), "7"]) == 2
    assert "HINDSIGHT_LLM_API_KEY is not set" in caplog.text


def test_bad_config_exits_2(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    config = tmp_path / "c.json"
    config.write_text(json.dumps({"colour": "black"}))
    monkeypatch.setenv("HINDSIGHT_LLM_API_KEY", "test-key")
    assert cli.main([str(PGN), "7", "--config", str(config)]) == 2
    assert "unknown keys colour" in caplog.text


Reply = Callable[[list[ModelMessage], AgentInfo], ModelResponse]


def user_texts(messages: list[ModelMessage]) -> list[str]:
    return [
        p.content
        for m in messages
        if isinstance(m, ModelRequest)
        for p in m.parts
        if isinstance(p, UserPromptPart) and isinstance(p.content, str)
    ]


def system_texts(messages: list[ModelMessage]) -> list[str]:
    return [
        p.content
        for m in messages
        if isinstance(m, ModelRequest)
        for p in m.parts
        if isinstance(p, SystemPromptPart)
    ]


def scripted() -> tuple[Reply, dict]:
    record: dict = {"names": set(), "descriptions": [], "returns": {}}

    def script(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        record["names"] = {t.name for t in info.function_tools}
        record["descriptions"] = [
            t.parameters_json_schema["properties"]["path"].get("description", "")
            for t in info.function_tools
        ]
        k = sum(isinstance(m, ModelResponse) for m in messages)
        if k == 0:
            record["system"] = system_texts(messages)[0]
            record["task"] = user_texts(messages)[0]
            return ModelResponse(
                parts=[
                    ToolCallPart("stockfish", {"path": ["b5"]}),
                    ToolCallPart("maia", {"path": []}),
                    ToolCallPart("view_board", {"path": ["b5"]}),
                ]
            )
        if k == 1:
            record["returns"] = {
                p.tool_name: p.content
                for m in messages
                if isinstance(m, ModelRequest)
                for p in m.parts
                if isinstance(p, ToolReturnPart)
            }
            return ModelResponse(parts=[TextPart("Here it is: {sect")])
        record["retry"] = user_texts(messages)[-1]
        return ModelResponse(parts=[TextPart(json.dumps(OUTPUT))])

    return script, record


def not_json(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
    return ModelResponse(parts=[TextPart("not json")])


def run_cli(
    reply: Reply,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    seen: dict,
    *extra: str,
    attempts: str = "2",
    pgn: Path = PGN,
    move: str = "7",
) -> int:
    def make_model(config: LlmSettings, key: str) -> FunctionModel:
        seen["key"] = key
        return FunctionModel(reply, model_name="scripted")

    monkeypatch.setattr(setup, "make_model", make_model)
    monkeypatch.setenv("HINDSIGHT_LLM_API_KEY", "test-key")
    monkeypatch.setenv("HINDSIGHT_PLAYER", "palastiandras")
    monkeypatch.setenv("HINDSIGHT_ENGINE_DEPTH", "8")
    monkeypatch.setenv("HINDSIGHT_EXPLAIN_ATTEMPTS", attempts)
    monkeypatch.setenv("HINDSIGHT_ENGINE_STOCKFISH", STOCKFISH or "stockfish")
    monkeypatch.setenv("HINDSIGHT_TRACES", str(tmp_path / "traces"))
    monkeypatch.setenv("HINDSIGHT_ENGINE_CACHE", str(tmp_path / "cache.json"))
    return cli.main([str(pgn), move, *extra])


needs_engines = pytest.mark.skipif(
    STOCKFISH is None or not MODEL.exists(), reason="stockfish or maia missing"
)


@needs_engines
def test_unparsable_answer_then_good_one(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture,
    caplog: pytest.LogCaptureFixture,
) -> None:
    seen = {}
    caplog.set_level(logging.INFO)
    reply, record = scripted()
    code = run_cli(reply, tmp_path, monkeypatch, seen)

    out, logs = capsys.readouterr().out, caplog.text
    assert code == 0
    result = json.loads(out)
    assert (result["id"], result["side"], result["move"]) == (
        "186802833334:13:b5",
        "player",
        "b5",
    )
    assert list(result) == ["v", "id", "game", "ply", "move", "side", "sections", "by"]
    assert "the explanation parses" in logs
    assert "the answer is not valid JSON" in record["retry"]
    assert "check" not in record["retry"]
    assert "passes" not in logs
    assert seen["key"] == "test-key"
    assert record["names"] == {"stockfish", "maia", "view_board"}
    assert all(record["descriptions"])
    system = record["system"]
    assert json.dumps(Draft.model_json_schema(), indent=2) in system
    for link in ("move:@game:PLY", "move:SAN,SAN,...", "sq:e4"):
        assert link in system
    for word in (
        "note",
        "weak",
        "Voice",
        "club player",
        "Plain English",
        "Code checks",
        "win points",
    ):
        assert word not in system
    for rule in (
        "The moves that stockfish and maia return are legal; do not check them.",
        "Do not write the JSON in your thinking; write it once, as your answer.",
    ):
        assert rule in system
    assert record["task"] == (
        "Move to explain: 7...b5, played by Black.\n"
        "White: the opponent, rated 1486.\n"
        "Black: the Player, rated 1466."
    )
    returns = record["returns"]
    assert returns["stockfish"].startswith(
        "White to move. Scores are from White's view."
    )
    assert returns["maia"].startswith("Black to move.")
    assert returns["view_board"].startswith("White to move.")
    assert (tmp_path / "cache.json").exists()


@needs_engines
def test_retry_message_lists_every_parse_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bad = {"sections": [{"id": "a", "heading": "h", "blocks": []}], "extra": 1}
    retries: list[str] = []

    def reply(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        texts = user_texts(messages)
        if len(texts) == 1:
            return ModelResponse(parts=[TextPart(json.dumps(bad))])
        retries.append(texts[-1])
        return ModelResponse(parts=[TextPart(json.dumps(OUTPUT))])

    assert run_cli(reply, tmp_path, monkeypatch, {}) == 0
    assert len(retries) == 1
    assert "unknown top-level field 'extra'" in retries[0]
    assert "sections[0].blocks:" in retries[0]
    assert retries[0].count("\n- ") == 2


@needs_engines
def test_task_for_an_opponent_move_without_ratings(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    lines = PGN.read_text().splitlines()
    kept = [x for x in lines if not x.startswith(("[WhiteElo", "[BlackElo"))]
    assert len(kept) == len(lines) - 2
    copy = tmp_path / "unrated.pgn"
    copy.write_text("\n".join(kept) + "\n")
    tasks: list[str] = []

    def reply(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        tasks.append(user_texts(messages)[0])
        return ModelResponse(parts=[TextPart(json.dumps(OUTPUT))])

    assert run_cli(reply, tmp_path, monkeypatch, {}, pgn=copy, move="8.") == 0
    assert tasks[0] == (
        "Move to explain: 8.Bb3, played by White.\n"
        "White: the opponent, rating unknown.\n"
        "Black: the Player, rating unknown."
    )


@needs_engines
def test_trace_file(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO)
    assert run_cli(scripted()[0], tmp_path, monkeypatch, {}) == 0

    files = list((tmp_path / "traces" / "186802833334" / "13").iterdir())
    assert len(files) == 1
    assert str(files[0]) in caplog.text
    text = files[0].read_text()
    names = {json.loads(line)["name"] for line in text.splitlines()}
    assert "explain" in names
    assert any(n.startswith("chat ") for n in names)
    assert "not valid JSON" in text
    assert "test-key" not in text


@needs_engines
def test_out_writes_the_explanation(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture,
) -> None:
    out = tmp_path / "game" / "explanations" / "13.json"
    code = run_cli(scripted()[0], tmp_path, monkeypatch, {}, "--out", str(out))

    assert code == 0
    assert capsys.readouterr().out == ""
    result = json.loads(out.read_text())
    assert result["id"] == "186802833334:13:b5"
    assert list(result) == ["v", "id", "game", "ply", "move", "side", "sections", "by"]
    assert [p.name for p in out.parent.iterdir()] == ["13.json"]


@needs_engines
def test_out_failing_run_keeps_old_file(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture,
) -> None:
    out = tmp_path / "out" / "13.json"
    out.parent.mkdir()
    out.write_text("old")

    assert run_cli(not_json, tmp_path, monkeypatch, {}, "--out", str(out)) == 1
    assert out.read_text() == "old"
    assert [p.name for p in out.parent.iterdir()] == ["13.json"]
    assert capsys.readouterr().out == ""


@needs_engines
def test_out_overwrites_old_file_on_pass(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    out = tmp_path / "out" / "13.json"
    out.parent.mkdir()
    out.write_text("old")

    assert run_cli(scripted()[0], tmp_path, monkeypatch, {}, "--out", str(out)) == 0
    assert json.loads(out.read_text())["id"] == "186802833334:13:b5"
    assert [p.name for p in out.parent.iterdir()] == ["13.json"]


@needs_engines
def test_no_attempt_parses_exits_1(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture,
    caplog: pytest.LogCaptureFixture,
) -> None:
    assert run_cli(not_json, tmp_path, monkeypatch, {}) == 1
    out, logs = capsys.readouterr().out, caplog.text
    assert out == ""
    assert "no attempt parses" in logs
    assert "nothing printed" in logs
    assert "the answer is not valid JSON" in logs


@needs_engines
def test_tool_call_limit_ends_the_run(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setenv("HINDSIGHT_EXPLAIN_MAX_TOOL_CALLS", "1")
    seen_texts: list[str] = []

    def calls_forever(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        seen_texts.extend(user_texts(messages))
        return ModelResponse(parts=[ToolCallPart("view_board", {"path": []})])

    assert run_cli(calls_forever, tmp_path, monkeypatch, {}, attempts="3") == 1
    assert "UsageLimitExceeded" in caplog.text
    assert not any("does not parse" in t for t in seen_texts)


def test_maia_load_failure_exits_2(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture,
    caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setattr(setup, "Maia", lambda: Maia(tmp_path / "missing.onnx"))
    assert run_cli(not_json, tmp_path, monkeypatch, {}) == 2
    assert capsys.readouterr().out == ""
    assert "cannot load the Maia model" in caplog.text


def test_task_reports_a_zero_rating_not_unknown() -> None:
    game = replace(
        Game.from_pgn(str(PGN), "palastiandras"), white_elo=0, black_elo=None
    )
    lines = prompt.task(game, 13).splitlines()
    assert lines[1] == "White: the opponent, rated 0."
    assert lines[2] == "Black: the Player, rating unknown."
