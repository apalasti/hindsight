import asyncio
import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any, cast

import pytest
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from pydantic_ai import Agent
from pydantic_ai.exceptions import ModelHTTPError
from pydantic_ai.messages import ModelMessage, ModelResponse, TextPart, ToolCallPart
from pydantic_ai.models.function import AgentInfo, FunctionModel
from pydantic_ai.models.instrumented import InstrumentationSettings, InstrumentedModel

from hindsight.agent import LlmSettings, make_agent
from hindsight.analysis.engine import Engine, EngineSettings
from hindsight.analysis.game import Game
from hindsight.analysis.maia import Maia
from hindsight.explain import ExplainFailedError, Explanation, explain
from tests.explain.support import OUTPUT, PGN, Reply, user_texts

pytestmark = pytest.mark.skipif(not PGN.exists(), reason="test game missing")

GOOD = TextPart(json.dumps(OUTPUT))
BAD = TextPart("not json")
VIEW = ToolCallPart("view_board", {"path": []})
BAD_CALL = ToolCallPart("view_board", {"path": 3})


def replies(*parts: TextPart | ToolCallPart) -> tuple[Reply, list[list[ModelMessage]]]:
    """A model that answers with one part per request, and the messages it gets."""
    left = iter(parts)
    requests: list[list[ModelMessage]] = []

    def reply(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        requests.append(list(messages))
        return ModelResponse(parts=[next(left)])

    return reply, requests


@pytest.fixture
def engine(tmp_path: Path) -> Iterator[Engine]:
    settings = EngineSettings(
        stockfish=str(tmp_path / "no-such-stockfish"),
        depth=8,
        cache=tmp_path / "cache.json",
    )
    with Engine(settings) as engine:
        yield engine


def run(agent: Agent, engine: Engine, **limits: Any) -> Explanation:
    game = Game.from_pgn(str(PGN), "palastiandras")
    return asyncio.run(explain(agent, game, 13, engine, cast(Maia, None), **limits))


def agent_of(reply: Reply) -> Agent:
    return Agent(FunctionModel(reply, model_name="scripted"))


def test_bad_answer_then_good_one(engine: Engine) -> None:
    reply, requests = replies(BAD, GOOD)
    explanation = run(agent_of(reply), engine)
    assert explanation.id == "186802833334:13:b5"
    assert len(requests) == 2


def test_the_retry_message_lists_every_parse_error(engine: Engine) -> None:
    bad = {"sections": [{"id": "a", "heading": "h", "blocks": []}], "extra": 1}
    reply, requests = replies(TextPart(json.dumps(bad)), GOOD)
    run(agent_of(reply), engine)
    retry = user_texts(requests[1])[-1]
    assert "unknown top-level field 'extra'" in retry
    assert "sections[0].blocks:" in retry
    assert retry.count("\n- ") == 2


def test_used_up_attempts_give_the_last_parse_errors(engine: Engine) -> None:
    last = TextPart(json.dumps({"sections": [], "extra": 1}))
    reply, requests = replies(BAD, last)
    with pytest.raises(ExplainFailedError) as error:
        run(agent_of(reply), engine, attempts=2)
    assert len(requests) == 2
    assert len(error.value.errors) == 2
    assert error.value.errors[0].startswith("sections: ")
    assert error.value.errors[1].startswith("unknown top-level field 'extra'")


def test_one_attempt_does_not_retry(engine: Engine) -> None:
    reply, requests = replies(BAD, GOOD)
    with pytest.raises(ExplainFailedError, match="not valid JSON"):
        run(agent_of(reply), engine, attempts=1)
    assert len(requests) == 1


def test_a_model_error_ends_the_run(engine: Engine) -> None:
    def reply(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        raise ModelHTTPError(status_code=500, model_name="scripted", body="down")

    with pytest.raises(ExplainFailedError) as error:
        run(agent_of(reply), engine)
    [message] = error.value.errors
    assert message.startswith("model: ModelHTTPError: ")
    assert "down" in message


def test_a_refused_connection_is_a_model_error(engine: Engine) -> None:
    settings = LlmSettings(model="m", base_url="http://127.0.0.1:9/v1", api_key="k")
    with pytest.raises(ExplainFailedError, match="model: ModelConnectionError: "):
        run(make_agent(settings, TracerProvider()), engine)


def test_no_tool_limit_by_default(engine: Engine) -> None:
    reply, requests = replies(*[VIEW] * 30, GOOD)
    run(agent_of(reply), engine)
    assert len(requests) == 31


def test_a_tool_limit_ends_the_run(engine: Engine) -> None:
    reply, requests = replies(VIEW, VIEW, GOOD)
    with pytest.raises(ExplainFailedError, match="model: UsageLimitExceeded: "):
        run(agent_of(reply), engine, max_tool_calls=1)
    assert len(requests) == 2


def test_each_attempt_may_have_a_bad_tool_call(engine: Engine) -> None:
    reply, _ = replies(BAD_CALL, BAD, BAD_CALL, GOOD)
    assert run(agent_of(reply), engine, attempts=2).move == "b5"


def test_a_stockfish_failure_passes_through(engine: Engine) -> None:
    reply, _ = replies(ToolCallPart("stockfish", {"path": []}))
    with pytest.raises(FileNotFoundError, match="no-such-stockfish"):
        run(agent_of(reply), engine)


def test_the_trace_holds_the_game_and_the_ply(engine: Engine) -> None:
    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    reply, _ = replies(GOOD)
    model = InstrumentedModel(
        FunctionModel(reply, model_name="scripted"),
        InstrumentationSettings(tracer_provider=provider),
    )
    run(Agent(model), engine)
    [span] = [
        s for s in exporter.get_finished_spans() if s.name.startswith("invoke_agent")
    ]
    assert json.loads(str(span.attributes["metadata"])) == {
        "game": "186802833334",
        "ply": 13,
    }


def test_an_answer_that_cannot_be_written_is_tried_again(engine: Engine) -> None:
    lone_surrogate = TextPart(GOOD.content.replace('"text": "', '"text": "\\ud83d', 1))
    assert lone_surrogate != GOOD
    reply, requests = replies(lone_surrogate, GOOD)
    run(agent_of(reply), engine).model_dump_json()
    assert len(requests) == 2
