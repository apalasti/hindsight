import asyncio

import pytest
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import StatusCode
from pydantic_ai.messages import (
    ModelMessage,
    ModelResponse,
    TextPart,
    ThinkingPart,
    ToolCallPart,
    ToolReturnPart,
)
from pydantic_ai.models.function import AgentInfo, FunctionModel
from pydantic_ai.usage import UsageLimits

from hindsight.explain import loop
from hindsight.explain.contract import By, Explanation, Section


def outputs_model(outputs: list[str]) -> FunctionModel:
    calls = iter(outputs)

    def reply(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        return ModelResponse(parts=[TextPart(next(calls))])

    return FunctionModel(reply, model_name="fake")


class FakePrompter(loop.Prompter):
    async def system(self) -> str:
        return "system text"

    async def task(self) -> str:
        return "task text"

    async def fix(self, errors: list[str]) -> str:
        return "fix: " + "; ".join(errors)


class NumberParser(loop.Parser):
    async def parse(self, output: str) -> Explanation:
        if not output.isdigit():
            raise loop.ParseError([f"not a number: {output}"])
        section = Section(
            id="s", heading=output, blocks=[{"type": "text", "text": "t"}]
        )
        by = By(model="m", engine="e", depth=1)
        return Explanation(
            id="g:0:e4",
            game="g",
            ply=0,
            move="e4",
            side="player",
            sections=[section],
            by=by,
        )


class CountChecker(loop.Checker):
    async def check(self, explanation: Explanation) -> list[str]:
        return [f"bad {i}" for i in range(int(explanation.sections[0].heading))]


class BrokenChecker(loop.Checker):
    async def check(self, explanation: Explanation) -> list[str]:
        raise ValueError("nope")


class Spans:
    def __init__(self):
        self.exporter = InMemorySpanExporter()
        self.provider = TracerProvider()
        self.provider.add_span_processor(SimpleSpanProcessor(self.exporter))

    def all(self):
        return self.exporter.get_finished_spans()


def run(model, spans=None, attempts=4, checker=None, tools=(), **kw):
    return asyncio.run(
        loop.run(
            model,
            FakePrompter(),
            NumberParser(),
            checker or CountChecker(),
            list(tools),
            attempts,
            (spans or Spans()).provider,
            UsageLimits(tool_calls_limit=3),
            **kw,
        )
    )


def parent_id(span):
    return span.parent.span_id if span.parent else None


def by_name(spans):
    return {s.name: s for s in spans}


def attempt_errors(spans):
    found = sorted(
        (s for s in spans.all() if s.name.startswith("attempt ")),
        key=lambda s: int(s.name.split()[1]),
    )
    return [list(s.attributes["errors"]) for s in found]


def test_best_is_fewest_errors_later_on_tie():
    spans = Spans()
    explanation, errors = run(outputs_model(["2", "1", "3", "1"]), spans)
    assert [len(e) for e in attempt_errors(spans)] == [2, 1, 3, 1]
    assert errors == ["bad 0"]
    assert explanation.sections[0].heading == "1"


def test_parsed_beats_unparsed_with_fewer_errors():
    explanation, errors = run(outputs_model(["2", "x"]), Spans(), attempts=2)
    assert explanation.sections[0].heading == "2"
    assert errors == ["bad 0", "bad 1"]


def test_nothing_parsed_returns_none():
    spans = Spans()
    explanation, errors = run(outputs_model(["x", "y"]), spans, attempts=2)
    assert explanation is None
    assert errors == ["not a number: y"]
    parses = [s for s in spans.all() if s.name == "parse"]
    assert [s.attributes["ok"] for s in parses] == [False, False]
    assert not any(s.name == "check" for s in spans.all())


def test_stops_early_on_success():
    spans = Spans()
    explanation, errors = run(outputs_model(["2", "0", "1"]), spans)
    assert len(attempt_errors(spans)) == 2
    assert errors == []
    assert explanation.sections[0].heading == "0"


def test_span_tree_and_attributes():
    spans = Spans()
    run(outputs_model(["1", "0"]), spans, labels={"game": "g1", "ply": 13})
    spans = spans.all()
    ids = {s.context.span_id: s for s in spans}
    names = by_name(spans)
    root = names["explain"]
    assert parent_id(root) is None
    assert root.attributes["game"] == "g1"
    assert root.attributes["ply"] == 13
    assert root.attributes["model"] == "fake"
    assert root.attributes["attempts"] == 4
    assert root.attributes["prompter"] == f"{__name__}:FakePrompter"
    assert root.attributes["parser"] == f"{__name__}:NumberParser"
    assert root.attributes["checker"] == f"{__name__}:CountChecker"

    a1, a2 = names["attempt 1"], names["attempt 2"]
    assert parent_id(a1) == parent_id(a2) == root.context.span_id
    assert a1.attributes["output"] == "1"
    assert a1.attributes["usage.requests"] == 1

    def children(parent):
        return [s for s in spans if parent_id(s) == parent.context.span_id]

    a1_kids = {s.name for s in children(a1)}
    assert {"parse", "check", "fix"} <= a1_kids
    assert any(n.startswith("invoke_agent") for n in a1_kids)
    assert "fix" not in {s.name for s in children(a2)}

    checks = [s for s in spans if s.name == "check"]
    first = next(s for s in checks if parent_id(s) == a1.context.span_id)
    assert first.attributes["errors"] == ("bad 0",)
    assert first.attributes["ok"] is False
    second = next(s for s in checks if parent_id(s) == a2.context.span_id)
    assert second.attributes["ok"] is True
    assert names["fix"].attributes["message"] == "fix: bad 0"

    chat = next(s for s in spans if s.name.startswith("chat"))
    invoke = ids[parent_id(chat)]
    assert invoke.name.startswith("invoke_agent")
    assert ids[parent_id(invoke)].name.startswith("attempt")


def test_second_attempt_continues_conversation_with_fix():
    seen: list[list[ModelMessage]] = []
    outputs = iter(["1", "0"])

    def reply(messages, info):
        seen.append(list(messages))
        return ModelResponse(parts=[TextPart(next(outputs))])

    run(FunctionModel(reply, model_name="fake"), Spans())
    second = seen[1]
    assert len(second) == 3
    last = second[-1].parts[-1]
    assert last.content == "fix: bad 0"


def test_tool_calls_make_execute_tool_spans():
    def double(x: int) -> int:
        """Double x."""
        return 2 * x

    def reply(messages, info):
        if any(isinstance(p, ToolReturnPart) for m in messages for p in m.parts):
            return ModelResponse(parts=[TextPart("0")])
        return ModelResponse(parts=[ToolCallPart("double", {"x": 4})])

    spans = Spans()
    _, errors = run(FunctionModel(reply, model_name="fake"), spans, tools=[double])
    assert errors == []
    tool = next(s for s in spans.all() if s.name.startswith("execute_tool"))
    assert tool.attributes["gen_ai.tool.name"] == "double"
    assert "8" in str(tool.attributes["gen_ai.tool.call.result"])


def test_thinking_part_in_chat_span():
    def reply(messages, info):
        return ModelResponse(parts=[ThinkingPart("deep thought"), TextPart("0")])

    spans = Spans()
    run(FunctionModel(reply, model_name="fake"), spans)
    chat = next(s for s in spans.all() if s.name.startswith("chat"))
    out = chat.attributes["gen_ai.output.messages"]
    assert '"thinking"' in out
    assert "deep thought" in out


def test_model_exception_counts_as_attempt_and_loop_goes_on():
    calls = iter(["boom", "0"])

    def reply(messages, info):
        value = next(calls)
        if value == "boom":
            raise RuntimeError("down")
        return ModelResponse(parts=[TextPart(value)])

    spans = Spans()
    _, errors = run(FunctionModel(reply, model_name="fake"), spans)
    assert attempt_errors(spans) == [["model: RuntimeError: down"], []]
    assert errors == []
    a1 = by_name(spans.all())["attempt 1"]
    assert a1.attributes["output"] == ""
    assert a1.status.status_code == StatusCode.ERROR
    assert any(e.name == "exception" for e in a1.events)


def test_tool_call_limit_is_a_model_error():
    def loop_tool() -> str:
        """Do nothing."""
        return "again"

    def reply(messages, info):
        return ModelResponse(parts=[ToolCallPart("loop_tool", {})])

    spans = Spans()
    explanation, _ = run(
        FunctionModel(reply, model_name="fake"), spans, attempts=2, tools=[loop_tool]
    )
    assert explanation is None
    found = attempt_errors(spans)
    assert len(found) == 2
    assert all(e[0].startswith("model: UsageLimitExceeded") for e in found)


def test_check_exception_propagates():
    with pytest.raises(ValueError, match="nope"):
        run(outputs_model(["0", "0"]), Spans(), attempts=2, checker=BrokenChecker())


def test_attempts_below_one_is_value_error():
    with pytest.raises(ValueError, match="attempts must be at least 1"):
        run(outputs_model(["0"]), Spans(), attempts=0)


def test_failed_attempt_next_uses_good_history():
    def loop_tool() -> str:
        """Do nothing."""
        return "again"

    seen: list[list[ModelMessage]] = []
    state = {"n": 0}

    def reply(messages, info):
        seen.append(list(messages))
        state["n"] += 1
        if state["n"] == 1:
            return ModelResponse(parts=[TextPart("1")])
        if state["n"] <= 5:
            return ModelResponse(parts=[ToolCallPart("loop_tool", {})])
        return ModelResponse(parts=[TextPart("0")])

    spans = Spans()
    run(FunctionModel(reply, model_name="fake"), spans, attempts=3, tools=[loop_tool])

    found = attempt_errors(spans)
    assert [bool(e) for e in found] == [True, True, False]
    assert found[1][0].startswith("model: UsageLimitExceeded")
    good = seen[1][:2]
    third_call = seen[-1]
    assert third_call[: len(good)] == good
    assert len(third_call) == len(good) + 1
    assert not any(isinstance(p, ToolCallPart) for m in third_call for p in m.parts)

    by = by_name(spans.all())
    assert by["attempt 2"].attributes["failed"] is True
    assert by["attempt 1"].attributes["failed"] is False


def test_model_settings_reach_the_request():
    seen = []

    def reply(messages, info):
        seen.append(info.model_settings)
        return ModelResponse(parts=[TextPart("0")])

    run(FunctionModel(reply, model_name="fake", settings={"max_tokens": 7}))
    assert seen[0]["max_tokens"] == 7
