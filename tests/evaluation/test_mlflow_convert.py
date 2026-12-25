import asyncio
import json
from typing import Any

from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from pydantic_ai import Agent, ModelRetry, TextOutput
from pydantic_ai.messages import ModelMessage, ModelResponse, TextPart
from pydantic_ai.models.function import AgentInfo, FunctionModel
from pydantic_ai.models.instrumented import InstrumentationSettings, InstrumentedModel

from scripts.mlflow_convert import otlp


def reply(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
    return ModelResponse(parts=[TextPart("bad" if len(messages) == 1 else "good")])


def draft(text: str) -> str:
    if text == "bad":
        raise ModelRetry("fix it")
    return text


def recorded_run() -> list[dict[str, Any]]:
    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    settings = InstrumentationSettings(
        tracer_provider=provider, include_content=True, version=6
    )
    agent = Agent(InstrumentedModel(FunctionModel(reply), settings))
    asyncio.run(
        agent.run(
            "the task",
            instructions="the instructions",
            output_type=TextOutput(draft),
            metadata={"game": "g1", "ply": 13},
        )
    )
    return [json.loads(s.to_json()) for s in exporter.get_finished_spans()]


def converted_root(spans: list[dict[str, Any]]) -> tuple[str, dict[str, Any]]:
    converted = otlp(spans)["resourceSpans"][0]["scopeSpans"][0]["spans"]
    (root,) = [s for s in converted if "parentSpanId" not in s]
    return root["name"], {
        a["key"]: json.loads(a["value"]["stringValue"])
        for a in root["attributes"]
        if a["key"].startswith("mlflow.")
    }


def test_agent_root_shows_the_conversation() -> None:
    name, attributes = converted_root(recorded_run())

    assert name == "explain g1 ply 13"
    assert attributes["mlflow.spanInputs"] == "the task"
    assert attributes["mlflow.spanOutputs"] == "good"
    chat = attributes["mlflow.chat.messages"]
    assert [m["role"] for m in chat] == [
        "system",
        "user",
        "assistant",
        "user",
        "assistant",
    ]
    assert chat[0]["content"] == "the instructions"
    assert "fix it" in chat[3]["content"]


def test_old_explain_root() -> None:
    spans = recorded_run()
    root = spans[-1]
    root["name"] = "explain"
    root["attributes"] = {"game": "g1", "ply": 13}

    name, attributes = converted_root(spans)

    assert name == "explain g1 ply 13"
    assert attributes["mlflow.spanInputs"] == "the task"
    assert attributes["mlflow.spanOutputs"] == "good"
