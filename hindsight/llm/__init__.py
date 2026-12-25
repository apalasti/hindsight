"""LLM plumbing: the chat model, and the loop of model requests and tool calls."""

from collections.abc import Callable, Sequence
from typing import Any

from opentelemetry.sdk.trace import TracerProvider
from pydantic import BaseModel, ConfigDict, SecretStr
from pydantic_ai import Agent
from pydantic_ai.messages import (
    ModelMessage,
    ModelRequest,
    ModelResponse,
    SystemPromptPart,
    ToolCallPart,
)
from pydantic_ai.models import Model
from pydantic_ai.models.instrumented import InstrumentationSettings, InstrumentedModel
from pydantic_ai.models.openai import OpenAIChatModel, OpenAIChatModelSettings
from pydantic_ai.providers.ollama import OllamaProvider
from pydantic_ai.usage import RunUsage, UsageLimits


class LlmSettings(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    model: str
    base_url: str
    reasoning_effort: str = "high"
    max_tokens: int = 32000
    timeout: int = 900
    api_key: SecretStr | None = None


def make_model(settings: LlmSettings, key: str) -> Model:
    """The chat model for the settings, with its request settings."""
    return OpenAIChatModel(
        settings.model,
        provider=OllamaProvider(base_url=settings.base_url, api_key=key),
        settings=OpenAIChatModelSettings(
            openai_reasoning_effort=settings.reasoning_effort,  # ty: ignore[invalid-argument-type]
            max_tokens=settings.max_tokens,
            timeout=settings.timeout,
        ),
    )


def instrument(model: Model, provider: TracerProvider) -> Model:
    """The model, with its requests and tool calls recorded as spans of the provider."""
    return InstrumentedModel(
        model,
        InstrumentationSettings(
            tracer_provider=provider, include_content=True, version=6
        ),
    )


async def loop(
    model: Model,
    messages: Sequence[ModelMessage],
    tools: Sequence[Callable[..., Any]],
    *,
    max_tool_calls: int = 24,
) -> list[ModelMessage]:
    """The input history plus the new messages once the model answers in text; raises on model errors and the tool-call limit."""
    agent = Agent(model, tools=list(tools), output_type=str)
    result = await agent.run(
        None,
        message_history=list(messages),
        usage_limits=UsageLimits(tool_calls_limit=max_tool_calls, request_limit=None),
    )
    return [*messages, *result.new_messages()]


def system(text: str) -> ModelMessage:
    return ModelRequest(parts=[SystemPromptPart(text)])


def user(text: str) -> ModelMessage:
    return ModelRequest.user_text_prompt(text)


def text(messages: Sequence[ModelMessage]) -> str:
    """The text of the last response."""
    for message in reversed(messages):
        if isinstance(message, ModelResponse):
            return message.text or ""
    raise ValueError("no model response in the messages")


def usage(messages: Sequence[ModelMessage]) -> RunUsage:
    """Requests, tool calls and tokens summed from the responses."""
    total = RunUsage()
    for message in messages:
        if isinstance(message, ModelResponse):
            total.incr(message.usage)
            total.requests += 1
            total.tool_calls += sum(isinstance(p, ToolCallPart) for p in message.parts)
    return total
