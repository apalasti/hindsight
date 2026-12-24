import asyncio

import pytest
from pydantic_ai.exceptions import UsageLimitExceeded
from pydantic_ai.messages import (
    ModelMessage,
    ModelRequest,
    ModelResponse,
    ModelResponsePart,
    SystemPromptPart,
    TextPart,
    ThinkingPart,
    ToolCallPart,
    ToolReturnPart,
)
from pydantic_ai.models.function import AgentInfo, FunctionModel
from pydantic_ai.usage import RequestUsage, RunUsage

from hindsight import llm

USAGE = RequestUsage(input_tokens=10, output_tokens=3)


def respond(*parts: ModelResponsePart) -> ModelResponse:
    return ModelResponse(parts=list(parts), usage=USAGE)


def add_tool_model(calls: list[list[ModelMessage]] | None = None) -> FunctionModel:
    def reply(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        if calls is not None:
            calls.append(messages)
            assert info.instructions is None
        if not any(isinstance(m, ModelResponse) for m in messages):
            return respond(ToolCallPart("add", {"a": 2, "b": 3}))
        return respond(TextPart("done"))

    return FunctionModel(reply, model_name="scripted")


def add(a: int, b: int) -> int:
    """Add two numbers.

    Args:
        a: first
        b: second
    """
    return a + b


def test_returns_the_input_history_then_the_new_messages() -> None:
    history = [llm.system("be brief"), llm.user("2+3?")]
    before = list(history)

    out = asyncio.run(llm.loop(add_tool_model(), history, [add]))

    assert history == before
    assert out[0] is history[0]
    assert out[1] is history[1]
    assert isinstance(out[2], ModelResponse)
    assert isinstance(out[2].parts[0], ToolCallPart)
    returns = [p for m in out[3:] for p in m.parts if isinstance(p, ToolReturnPart)]
    assert [r.content for r in returns] == [5]
    assert llm.text(out) == "done"


def test_system_message_stays_first() -> None:
    calls: list[list[ModelMessage]] = []
    model = add_tool_model(calls)
    first = asyncio.run(
        llm.loop(model, [llm.system("be brief"), llm.user("go")], [add])
    )

    calls.clear()
    asyncio.run(llm.loop(model, [*first, llm.user("again")], [add]))

    head = calls[0][0].parts[0]
    assert isinstance(head, SystemPromptPart)
    assert head.content == "be brief"


def test_tool_call_limit_raises() -> None:
    ran = []

    def tick() -> str:
        """Do nothing."""
        ran.append(1)
        return "ok"

    def reply(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        return respond(ToolCallPart("tick", {}))

    with pytest.raises(UsageLimitExceeded):
        asyncio.run(
            llm.loop(
                FunctionModel(reply),
                [llm.user("go")],
                [tick],
                max_tool_calls=2,
            )
        )
    assert len(ran) == 2


def test_text_is_the_last_response() -> None:
    messages = [
        llm.system("s"),
        llm.user("u"),
        respond(ThinkingPart("hm"), TextPart("a")),
        llm.user("again"),
        respond(TextPart("b")),
    ]
    assert llm.text(messages) == "b"
    with pytest.raises(ValueError, match="no model response"):
        llm.text([llm.user("u")])


def test_usage_sums_the_responses() -> None:
    messages = [
        llm.user("u"),
        respond(ToolCallPart("a", {}), ToolCallPart("b", {})),
        ModelRequest.user_text_prompt("r"),
        respond(TextPart("x")),
    ]
    assert llm.usage(messages) == RunUsage(
        requests=2, tool_calls=2, input_tokens=20, output_tokens=6
    )


def test_a_model_error_propagates() -> None:
    def reply(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        raise ConnectionError("down")

    with pytest.raises(ConnectionError, match="down"):
        asyncio.run(llm.loop(FunctionModel(reply), [llm.user("go")], []))
