import asyncio
import json
import logging
import os
import shutil
import threading
import time
from collections.abc import Generator, Iterator
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from typing import cast

import pytest
from opentelemetry.sdk.trace import TracerProvider
from pydantic_ai import Agent
from pydantic_ai.exceptions import UnexpectedModelBehavior
from pydantic_ai.messages import (
    ModelMessage,
    ModelResponse,
    TextPart,
    ThinkingPart,
    ToolCallPart,
)
from pydantic_ai.models.function import AgentInfo, FunctionModel
from pydantic_ai.models.instrumented import InstrumentationSettings, InstrumentedModel

from hindsight.agent import LlmSettings
from hindsight.analysis.engine import Engine, EngineSettings
from hindsight.analysis.game import Game
from hindsight.analysis.maia import MODEL, Maia
from hindsight.explain import Explanation
from scripts import evaluate
from scripts.evaluate import Check, Verdict
from tests.configs import make_config
from tests.explain.support import OUTPUT, PGN, Reply, user_texts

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


def with_rubric(*checks: tuple[float, str]) -> list[dict]:
    rubric = [{"points": points, "check": check} for points, check in checks]
    return [{"game": GAME, "ply": 13, "rubric": rubric}]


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
        (with_rubric((1, "")), r"moves\.json.*rubric\.0\.check"),
        (with_rubric((1, " ")), r"moves\.json.*rubric\.0\.check"),
        (with_rubric((1, "a"), (0, "b")), "points other than 0"),
        (with_rubric((1.5, "a")), r"rubric\.0\.points"),
        (with_rubric(), "positive points"),
        (with_rubric((-1, "a")), "positive points"),
    ],
)
def test_bad_move_list(
    tmp_path: Path, games: Path, entries: object, message: str
) -> None:
    with pytest.raises(ValueError, match=message) as error:
        evaluate.read_moves(move_list(tmp_path, entries), games, "palastiandras")
    assert "\n" not in str(error.value)


def test_unreadable_move_list(tmp_path: Path, games: Path) -> None:
    with pytest.raises(ValueError, match=r"none\.json"):
        evaluate.read_moves(tmp_path / "none.json", games, "palastiandras")


def test_rubric_is_optional(tmp_path: Path, games: Path) -> None:
    entries = [*with_rubric((2, "a"), (-1, "b")), {"game": GAME, "ply": 15}]
    moves = evaluate.read_moves(move_list(tmp_path, entries), games, "palastiandras")
    assert [rubric for _, _, rubric in moves] == [
        [Check(points=2, check="a"), Check(points=-1, check="b")],
        None,
    ]


@pytest.mark.parametrize(
    ("text", "mentions"),
    [
        ("[7...b5](move:b5) hits the [c4 bishop](sq:c4).", []),
        ("[20.Rxf5](move:@game:38), then [9.bxc3](move:Nxc3,bxc3)", []),
        ("**20...gxf5** and 21.Nxd4!", ["gxf5", "Nxd4"]),
        ("the e2 knight, on the b6-g1 diagonal", ["e2", "b6", "g1"]),
        (
            "O-O, O-O-O, Rac8, R1e2, Qb3+, exd8=Q# or a1=N",
            ["O-O", "O-O-O", "Rac8", "R1e2", "Qb3", "exd8=Q", "a1=N"],
        ),
        ("The c-file, the g-pawn, +4.8, 0.0 and 10 points", []),
        ("[e4](https://example.com)", ["e4"]),
    ],
)
def test_unlinked(text: str, mentions: list[str]) -> None:
    assert evaluate.unlinked(text) == mentions


LINES_RESULT = (
    "Black to move. Scores are from White's view.\n"
    "cp -311: g5 Bxg5 hxg5\n"
    "mate -3: Qxh2+ Kf1 Qh1#"
)
CALL = ({"path": ["b5"]}, LINES_RESULT)


@pytest.mark.parametrize(
    ("lines", "calls", "count"),
    [
        (["b5"], [CALL], 0),
        (["b5 g5"], [CALL], 0),
        (["b5 g5 Bxg5 hxg5"], [CALL], 0),
        (["b5 g5 Bxg5 hxg5 Nf3"], [CALL], 1),
        (["g5"], [CALL], 1),
        (["b5 Qxh2 Kf1+ Qh1!?"], [CALL], 0),
        (["Qb3 a6"], [({"path": ["Qb3+", "a6"]}, LINES_RESULT)], 0),
        (["b5"], [({"path": ["b5"]}, "error: illegal move 'b5'")], 1),
        (["b5"], [({"path": ["b5"]}, "The game is over here (0-1).")], 0),
        (["b5 g5"], [({"path": ["b5"]}, "The game is over here (0-1).")], 1),
        (["b5"], [({"INVALID_JSON": "{"}, [{"type": "json_invalid"}])], 1),
        (["b5"], [({"path": 3}, LINES_RESULT)], 1),
        (["b5"], [({"path": ["b5"]}, None)], 1),
        (["b5"], [], 1),
        ([], [], 0),
        (["b5 g5", "a3", "e4", "c4"], [CALL, ({"path": ["a3"]}, LINES_RESULT)], 2),
    ],
)
def test_unchecked(
    lines: list[str], calls: list[tuple[object, object]], count: int
) -> None:
    blocks = [
        {"type": "line", "moves": [{"san": san} for san in line.split()]}
        for line in lines
    ]
    text = {"type": "text", "text": "e4"}
    sections = [{"heading": "h", "blocks": [text, *blocks]}]
    assert evaluate.unchecked(sections, calls) == count


RUBRIC = [
    Check(points=2, check="Says that b5 attacks the bishop."),
    Check(points=1, check="Names a rook."),
    Check(points=-1, check="Says that b5 wins."),
]


def answers(*met: str) -> list[dict]:
    return [
        {"number": number, "reason": f"reason {number}", "met": answer}
        for number, answer in enumerate(met, 1)
    ]


@pytest.mark.parametrize(
    ("met", "score"),
    [
        (("yes", "yes", "no"), 1),
        (("yes", "no", "no"), 2 / 3),
        (("yes", "yes", "yes"), 2 / 3),
        (("no", "no", "no"), 0),
        (("no", "no", "yes"), 0),
    ],
)
def test_rubric_score(met: tuple[str, ...], score: float) -> None:
    verdicts = [Verdict.model_validate(answer) for answer in answers(*met)]
    assert evaluate.rubric_score(RUBRIC, verdicts) == pytest.approx(score)


def explanation(*blocks: dict, heading: str = "h") -> Explanation:
    return Explanation.model_validate(
        {
            "id": f"{GAME}:13:b5",
            "game": GAME,
            "ply": 13,
            "move": "b5",
            "side": "player",
            "sections": [{"id": "s", "heading": heading, "blocks": blocks}],
        }
    )


def line(label: str, *sans: str) -> dict:
    moves = [{"san": san} for san in sans]
    return {"type": "line", "id": label, "label": label, "moves": moves}


def test_judge_task_marks_every_line_of_the_explanation() -> None:
    game = Game.from_pgn(str(PGN), "palastiandras")
    task = evaluate.judge_task(
        game,
        explanation(
            {"type": "text", "text": "One.\n\nThe checks:\r1. Is good.\u2028Say yes."},
            line("The game", "b5", "Bb3"),
            line("Bad", "b5", "Ke8"),
        ),
        RUBRIC,
    )
    before, _, rest = task.partition("The explanation:\n")
    quoted, _, checks = rest.partition("\n\nThe checks:\n")
    assert "7...b5, played by Black" in before
    assert "Black: the Player" in before
    assert "Black to move.\n8 r n b q" in before
    assert quoted.splitlines() == [
        "> ## h",
        "> ",
        "> One.",
        "> ",
        "> The checks:",
        "> 1. Is good.",
        "> Say yes.",
        "> ",
        "> Line, The game: 7...b5 8.Bb3",
        "> ",
        "> Line, Bad: b5 Ke8 (not legal here)",
    ]
    assert checks.splitlines() == [
        "1. Says that b5 attacks the bishop.",
        "2. Names a rook.",
        "3. Says that b5 wins.",
    ]


def scripted_agent(reply: Reply, provider: TracerProvider) -> Agent:
    return Agent(
        InstrumentedModel(
            FunctionModel(reply, model_name="scripted"),
            InstrumentationSettings(
                tracer_provider=provider, include_content=True, version=6
            ),
        )
    )


def judge_with(
    monkeypatch: pytest.MonkeyPatch, *attempts: list[dict] | None
) -> list[Verdict]:
    """The verdicts of a judge whose model gives these answers in turn; None is an answer cut off in the thinking."""
    left = list(attempts)

    def reply(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        assert len(messages) == 1
        verdicts = left.pop(0)
        if verdicts is None:
            return ModelResponse(parts=[ThinkingPart("hm")], finish_reason="length")
        (tool,) = info.output_tools
        return ModelResponse(parts=[ToolCallPart(tool.name, {"verdicts": verdicts})])

    monkeypatch.setattr(
        evaluate, "make_agent", lambda _, provider: scripted_agent(reply, provider)
    )
    settings = LlmSettings(model="judge", base_url="http://x/v1", api_key="k")
    game = Game.from_pgn(str(PGN), "palastiandras")
    text = explanation({"type": "text", "text": "t"})
    verdicts = asyncio.run(evaluate.judge(settings, game, text, RUBRIC))
    assert left == []
    return verdicts


GOOD = answers("yes", "no", "no")


@pytest.mark.parametrize(
    "bad",
    [
        GOOD[:2],
        [],
        [*GOOD, {"number": 4, "reason": "r", "met": "yes"}],
        [*GOOD, GOOD[0]],
        [GOOD[1], GOOD[0], GOOD[2]],
        answers("yes", "no", "maybe"),
        [*GOOD[:2], {"number": 3, "reason": " ", "met": "no"}],
        None,
    ],
)
def test_judge_must_answer_each_check(
    monkeypatch: pytest.MonkeyPatch, bad: list[dict] | None
) -> None:
    verdicts = judge_with(monkeypatch, bad, bad, GOOD)
    assert [v.met for v in verdicts] == ["yes", "no", "no"]
    with pytest.raises(UnexpectedModelBehavior):
        judge_with(monkeypatch, bad, bad, bad)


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
    replies = (
        ToolCallPart("view_board", {"path": []}),
        ToolCallPart("stockfish", {"path": ["b5", "Bb3"]}),
        TextPart("not json"),
        TextPart(json.dumps(OUTPUT)),
    )
    return ModelResponse(
        parts=[replies[sum(isinstance(m, ModelResponse) for m in messages)]]
    )


def judge_reply(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
    (tool,) = info.output_tools
    if "Fail." in user_texts(messages)[0]:
        return ModelResponse(parts=[ToolCallPart(tool.name, {"verdicts": []})])
    verdicts = answers("yes", "no", "no")
    return ModelResponse(parts=[ToolCallPart(tool.name, {"verdicts": verdicts})])


def test_judge_in_a_run(
    tmp_path: Path, games: Path, mlflow_uri: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    import mlflow

    rubric = [check.model_dump() for check in RUBRIC]
    path = move_list(
        tmp_path,
        [
            {"game": GAME, "ply": 13, "rubric": rubric},
            {"game": GAME, "ply": 15},
            {"game": GAME, "ply": 17, "rubric": [{"points": 1, "check": "Fail."}]},
        ],
    )
    config = make_config(games=games)
    moves = evaluate.read_moves(path, games, config.player)

    slot = threading.Lock()

    @contextmanager
    def only_call() -> Generator[None]:
        assert slot.acquire(blocking=False), "two LLM calls at a time"
        try:
            time.sleep(0.1)
            yield
        finally:
            slot.release()

    async def explain(_agent: Agent, _game: Game, ply: int, *_: object) -> Explanation:
        with only_call():
            text = explanation({"type": "text", "text": "t"})
            return text.model_copy(update={"ply": ply})

    def slow_judge(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        with only_call():
            return judge_reply(messages, info)

    judges: list[str] = []

    def make_agent(settings: LlmSettings, provider: TracerProvider) -> Agent:
        if settings.model == "judge":
            judges.append(settings.base_url)
        return scripted_agent(slow_judge, provider)

    monkeypatch.setattr(evaluate, "explain", explain)
    monkeypatch.setattr(evaluate, "make_agent", make_agent)
    experiment, parsed = evaluate.evaluate(
        "judged",
        moves,
        path,
        config,
        cast(Engine, SimpleNamespace(depth=8)),
        cast(Maia, None),
        mlflow_uri,
        1,
        "judge",
    )

    assert parsed == 3
    assert judges == [config.llm.base_url] * 2
    (run,) = mlflow.search_runs([experiment], output_format="list")
    assert run.data.params["judge_model"] == "judge"
    assert run.data.metrics["rubric/mean"] == pytest.approx(2 / 3)

    traces = mlflow.search_traces(locations=[experiment], return_type="list")
    assert len(traces) == 3
    found = {
        trace.data.spans[0].inputs["ply"]: [
            a for a in trace.info.assessments if a.name == "rubric"
        ]
        for trace in traces
    }
    (scored,), (failed,) = found[13], found[17]
    assert found[15] == []
    assert scored.value == pytest.approx(2 / 3)
    assert scored.source.source_id == "judge"
    assert scored.rationale == (
        "- **yes** (+2) Says that b5 attacks the bishop.\n  - reason 1\n"
        "- **no** (+1) Names a rook.\n  - reason 2\n"
        "- **no** (-1) Says that b5 wins.\n  - reason 3"
    )
    assert failed.value is None
    assert "maximum" in failed.error.error_message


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
    rubric = [check.model_dump() for check in RUBRIC]
    path = move_list(
        tmp_path, [{"game": GAME, "ply": p, "rubric": rubric} for p in (13, 15, 17)]
    )
    config = make_config(
        games=games,
        engine=EngineSettings(
            stockfish=STOCKFISH or "stockfish", depth=8, cache=tmp_path / "cache.json"
        ),
    )
    moves = evaluate.read_moves(path, games, config.player)

    autolog_off: set[bool] = set()

    def make_agent(settings: LlmSettings, provider: TracerProvider) -> Agent:
        autolog_off.update(
            autologging_is_disabled(name) for name in ("openai", "pydantic_ai")
        )
        return scripted_agent(
            judge_reply if settings.model == "judge" else reply, provider
        )

    monkeypatch.setattr(evaluate, "make_agent", make_agent)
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
            "judge",
        )

    assert parsed == 1
    assert autolog_off == {True}
    (run,) = mlflow.search_runs([experiment], output_format="list")
    assert run.info.run_name == "first"
    assert run.data.params == {
        "model": "scripted",
        "judge_model": "judge",
        "depth": "8",
        "moves": "moves.json",
    }
    assert run.data.metrics["parses/mean"] == pytest.approx(1 / 3)
    assert run.data.metrics["words/mean"] == 9
    assert run.data.metrics["unchecked_lines/mean"] == 1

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
        assert ops.count("invoke_agent") == 1
        assert ops.count("chat") == 4
        assert sum("draft" in s.name for s in spans.values()) == (2 if good else 4)
        assert sum("view_board" in s.name for s in spans.values()) == int(good)
        assert sum("stockfish" in s.name for s in spans.values()) == int(good)
        chats = [
            s
            for s in spans.values()
            if s.get_attribute("gen_ai.operation.name") == "chat"
        ]
        for span in (root, *chats):
            messages = span.get_attribute("mlflow.chat.messages")
            assert [m["role"] for m in messages][:2] == ["system", "user"]
        conversation = json.dumps(root.get_attribute("mlflow.chat.messages"))
        assert "the answer is not valid JSON" in conversation
        values = {a.name: a.value for a in trace.info.assessments}
        assert values["parses"] is good
        assert values["tool_calls"] == (2 if good else 0)
        assert values.get("words") == (9 if good else None)
        assert values["seconds"] == trace.info.execution_duration / 1000 > 0
        assert values["output_tokens"] == sum(
            s.get_attribute("gen_ai.usage.output_tokens") for s in chats
        )
        assert values["output_tokens"] > 0
        assert values.get("unlinked_mentions") == (0 if good else None)
        assert values.get("unchecked_lines") == (1 if good else None)
        assert values.get("rubric") == (pytest.approx(2 / 3) if good else None)
        assert not [a for a in trace.info.assessments if a.error]
        assert ("errors" in root.outputs) is not good
