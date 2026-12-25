import json
from collections.abc import AsyncIterator, Sequence
from pathlib import Path

import pytest
from prompt_toolkit.application import create_app_session
from prompt_toolkit.input import create_pipe_input
from prompt_toolkit.output import DummyOutput
from pydantic_ai import Agent, _cli
from pydantic_ai.messages import ModelMessage
from pydantic_ai.models.function import (
    AgentInfo,
    DeltaThinkingPart,
    DeltaToolCall,
    FunctionModel,
)
from pydantic_ai.models.instrumented import InstrumentationSettings, InstrumentedModel

from hindsight.analysis.game import Game
from hindsight.explain import __main__ as chat
from hindsight.explain import prompt
from tests.explain.support import OUTPUT, PGN, user_texts

pytestmark = pytest.mark.skipif(not PGN.exists(), reason="test game missing")

GOOD = json.dumps(OUTPUT)

type Delta = str | dict[int, DeltaToolCall] | dict[int, DeltaThinkingPart]
type Requests = list[tuple[list[ModelMessage], AgentInfo]]


@pytest.fixture(autouse=True)
def chat_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(_cli, "PYDANTIC_AI_HOME", tmp_path / "pydantic-ai")
    monkeypatch.setenv("HINDSIGHT_PLAYER", "palastiandras")
    monkeypatch.setenv("HINDSIGHT_TRACES", str(tmp_path / "traces"))
    monkeypatch.setenv("HINDSIGHT_ENGINE_CACHE", str(tmp_path / "cache.json"))


def run_chat(
    monkeypatch: pytest.MonkeyPatch, typed: str, *answers: Sequence[Delta]
) -> tuple[int, Requests]:
    """Run the chat with a model that gives one answer per request."""
    left = iter(answers)
    requests: Requests = []

    async def reply(
        messages: list[ModelMessage], info: AgentInfo
    ) -> AsyncIterator[Delta]:
        requests.append((list(messages), info))
        for delta in next(left):
            yield delta

    monkeypatch.setattr(
        chat,
        "make_agent",
        lambda _settings, provider: Agent(
            InstrumentedModel(
                FunctionModel(stream_function=reply),
                InstrumentationSettings(tracer_provider=provider),
            )
        ),
    )
    with (
        create_pipe_input() as keys,
        create_app_session(input=keys, output=DummyOutput()),
    ):
        keys.send_text(typed)
        return chat.main([str(PGN), "7"]), requests


def test_the_chat_starts_with_the_run_of_explain(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    code, requests = run_chat(monkeypatch, "/exit\r", [GOOD])
    assert code == 0
    [(messages, info)] = requests
    game = Game.from_pgn(str(PGN), "palastiandras")
    assert info.instructions == prompt.instructions()
    assert user_texts(messages) == [prompt.task(game, 13)]
    assert {t.name for t in info.function_tools} == {"stockfish", "maia", "view_board"}
    assert "attacks the [c4](sq:c4) bishop" in capsys.readouterr().out
    (trace,) = (tmp_path / "traces" / "186802833334" / "13").iterdir()
    assert "Move to explain: 7...b5" in trace.read_text()


def test_a_question_keeps_the_history(monkeypatch: pytest.MonkeyPatch) -> None:
    code, requests = run_chat(monkeypatch, "why?\r/exit\r", [GOOD], [GOOD])
    assert code == 0
    messages, info = requests[1]
    assert user_texts(messages)[-1] == "why?"
    assert len(messages) == 3
    assert info.instructions == prompt.instructions()


def test_bad_answers_are_tried_again(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
) -> None:
    code, requests = run_chat(
        monkeypatch, "why?\r/exit\r", ["not json"], [GOOD], ["not json"], [GOOD]
    )
    assert code == 0
    assert len(requests) == 4
    for retry in (requests[1], requests[3]):
        assert "the answer is not valid JSON" in user_texts(retry[0])[-1]
    assert "UnexpectedModelBehavior" not in capsys.readouterr().out


def test_no_explanation_exits_1(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    code, requests = run_chat(monkeypatch, "", *[["not json"]] * 4)
    assert code == 1
    assert len(requests) == 4
    assert "the answer is not valid JSON" in caplog.text


def test_the_chat_shows_the_thinking_and_the_tool_calls(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
) -> None:
    thinking = [
        {0: DeltaThinkingPart(content=text)}
        for text in ("The bishop", " is hit.\nIt must", " move.")
    ]
    call = {1: DeltaToolCall("view_board", '{"path":["b5"]}')}
    code, _ = run_chat(monkeypatch, "/exit\r", [*thinking, call], [GOOD])
    assert code == 0
    lines = [line.strip() for line in capsys.readouterr().out.splitlines()]
    first = lines.index("The bishop is hit.")
    assert lines[first + 1 : first + 3] == [
        "It must move.",
        '> view_board {"path":["b5"]}',
    ]


def test_missing_key_exits_2(caplog: pytest.LogCaptureFixture) -> None:
    assert chat.main([str(PGN), "7"]) == 2
    assert "HINDSIGHT_LLM_API_KEY is not set" in caplog.text


def test_plain_number_without_player_exits_2(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.delenv("HINDSIGHT_PLAYER")
    assert chat.main([str(PGN), "7"]) == 2
    assert "no player set" in caplog.text


def test_bad_config_exits_2(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    config = tmp_path / "c.json"
    config.write_text(json.dumps({"colour": "black"}))
    assert chat.main([str(PGN), "7", "--config", str(config)]) == 2
    assert "unknown keys colour" in caplog.text


def test_move_outside_the_game_exits_2(caplog: pytest.LogCaptureFixture) -> None:
    assert chat.main([str(PGN), "999"]) == 2
    assert "is not in the game" in caplog.text
