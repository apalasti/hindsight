import asyncio

import pytest
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from pydantic_ai.models import Model
from pydantic_ai.models.instrumented import InstrumentedModel
from pydantic_ai.models.test import TestModel

from hindsight.agent import LlmSettings, make_agent


def test_model_follows_settings() -> None:
    settings = LlmSettings(model="some-model", base_url="http://x/v1", api_key="k")
    model = make_agent(settings, TracerProvider()).model
    assert isinstance(model, Model)
    assert model.model_name == "some-model"
    assert model.settings == {
        "openai_reasoning_effort": "high",
        "max_tokens": 32000,
        "timeout": 900,
    }


@pytest.mark.parametrize("key", [None, ""])
def test_a_missing_key_fails(key: str | None) -> None:
    settings = LlmSettings(model="m", base_url="http://x/v1", api_key=key)
    with pytest.raises(ValueError, match="HINDSIGHT_LLM_API_KEY is not set"):
        make_agent(settings, TracerProvider())


def test_a_run_is_recorded_with_its_content() -> None:
    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    settings = LlmSettings(model="m", base_url="http://x/v1", api_key="k")
    agent = make_agent(settings, provider)
    assert isinstance(agent.model, InstrumentedModel)
    agent.model.wrapped = TestModel()
    asyncio.run(agent.run("the prompt"))
    [chat] = [s for s in exporter.get_finished_spans() if s.name.startswith("chat")]
    assert "the prompt" in str((chat.attributes or {})["gen_ai.input.messages"])
