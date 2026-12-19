"""The attempt loop: prompt, tools, parse, check, fix."""

import logging
import time
from collections.abc import Callable, Sequence
from typing import Any

from opentelemetry.trace import Span, Status, StatusCode, Tracer, TracerProvider
from pydantic_ai import Agent
from pydantic_ai.capabilities import Instrumentation
from pydantic_ai.messages import ModelMessage
from pydantic_ai.models import Model
from pydantic_ai.models.instrumented import InstrumentationSettings
from pydantic_ai.usage import RunUsage, UsageLimits

from hindsight.explain.contract import Explanation
from hindsight.explain.loop.checker import Checker
from hindsight.explain.loop.parser import ParseError, Parser
from hindsight.explain.loop.prompter import Prompter

log = logging.getLogger("hindsight.explain")


def implementation(part: object) -> str:
    """module:Class of a loop part, the form the config uses to select it."""
    cls = type(part)
    return f"{cls.__module__}:{cls.__qualname__}"


def _usage_attributes(usage: RunUsage) -> dict[str, int]:
    return {
        "usage.requests": usage.requests,
        "usage.tool_calls": usage.tool_calls,
        "usage.input_tokens": usage.input_tokens,
        "usage.output_tokens": usage.output_tokens,
        "usage.cache_read_tokens": usage.cache_read_tokens,
    }


async def run(
    model: Model,
    prompter: Prompter,
    parser: Parser,
    checker: Checker,
    tools: Sequence[Callable[..., Any]],
    attempts: int,
    tracer_provider: TracerProvider,
    usage_limits: UsageLimits,
    *,
    labels: dict[str, str | int] | None = None,
) -> tuple[Explanation | None, list[str]]:
    """The best explanation and its errors: parsed beats unparsed, then fewest errors, then the later attempt."""
    if attempts < 1:
        raise ValueError(f"attempts must be at least 1, got {attempts}")
    tracer = tracer_provider.get_tracer("hindsight.explain")

    agent = Agent(
        model,
        instructions=await prompter.system(),
        tools=list(tools),
        output_type=str,
        capabilities=[
            Instrumentation(
                InstrumentationSettings(
                    tracer_provider=tracer_provider, include_content=True, version=6
                )
            )
        ],
    )
    history: list[ModelMessage] = []
    prompt = await prompter.task()
    best: tuple[Explanation | None, list[str]] | None = None
    root_attrs: dict[str, Any] = dict(labels or {})
    root_attrs.update(
        model=model.model_name,
        attempts=attempts,
        prompter=implementation(prompter),
        parser=implementation(parser),
        checker=implementation(checker),
    )
    log.info(
        "prompter: %s, parser: %s, checker: %s",
        root_attrs["prompter"],
        root_attrs["parser"],
        root_attrs["checker"],
    )

    with tracer.start_as_current_span("explain", attributes=root_attrs):
        for n in range(1, attempts + 1):
            with tracer.start_as_current_span(f"attempt {n}") as span:
                start = time.monotonic()
                try:
                    result = await agent.run(
                        prompt,
                        message_history=history or None,
                        usage_limits=usage_limits,
                    )
                except Exception as exc:  # noqa: BLE001
                    _fail(span, exc)
                    output, usage, model_failed = "", RunUsage(), True
                    explanation, errors = None, [f"model: {type(exc).__name__}: {exc}"]
                else:
                    output, usage, model_failed = result.output, result.usage, False
                    history = result.all_messages()
                    explanation, errors = await _judge(tracer, parser, checker, output)

                seconds = time.monotonic() - start
                span.set_attribute("output", output)
                span.set_attribute("failed", model_failed)
                span.set_attribute("errors", errors)
                span.set_attribute("seconds", seconds)
                span.set_attributes(_usage_attributes(usage))
                log.info(
                    "attempt %d: %d errors, %.0f s, %d tool calls, %d output tokens",
                    n,
                    len(errors),
                    seconds,
                    usage.tool_calls,
                    usage.output_tokens,
                )

                if best is None or (explanation is None, len(errors)) <= (
                    best[0] is None,
                    len(best[1]),
                ):
                    best = (explanation, errors)
                if not errors:
                    break
                if n < attempts and not model_failed:
                    prompt = await prompter.fix(errors)
                    with tracer.start_as_current_span("fix") as fix_span:
                        fix_span.set_attribute("message", prompt)

    assert best is not None
    return best


def _fail(span: Span, exc: Exception) -> None:
    span.record_exception(exc)
    span.set_status(Status(StatusCode.ERROR, str(exc)))


async def _judge(
    tracer: Tracer, parser: Parser, checker: Checker, output: str
) -> tuple[Explanation | None, list[str]]:
    with tracer.start_as_current_span("parse") as span:
        try:
            explanation = await parser.parse(output)
        except ParseError as e:
            errors = e.errors
        except Exception as exc:  # noqa: BLE001
            _fail(span, exc)
            errors = [f"parse: {type(exc).__name__}: {exc}"]
        else:
            errors = []
        span.set_attribute("errors", errors)
        span.set_attribute("ok", not errors)
    if errors:
        return None, errors

    with tracer.start_as_current_span("check") as span:
        errors = list(await checker.check(explanation))
        span.set_attribute("errors", errors)
        span.set_attribute("ok", not errors)
    return explanation, errors
