"""The pydantic-ai agent for the configured chat model."""

from opentelemetry.sdk.trace import TracerProvider
from pydantic import BaseModel, ConfigDict, SecretStr
from pydantic_ai import Agent
from pydantic_ai.models.instrumented import InstrumentationSettings, InstrumentedModel
from pydantic_ai.models.openai import OpenAIChatModel, OpenAIChatModelSettings
from pydantic_ai.providers.ollama import OllamaProvider


class LlmSettings(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    model: str
    base_url: str
    reasoning_effort: str = "high"
    max_tokens: int = 32000
    timeout: int = 900
    api_key: SecretStr | None = None


def make_agent(settings: LlmSettings, provider: TracerProvider) -> Agent:
    """An agent that records its runs as spans of the provider; ValueError if there is no API key."""
    if not settings.api_key:
        raise ValueError("HINDSIGHT_LLM_API_KEY is not set")
    model = OpenAIChatModel(
        settings.model,
        provider=OllamaProvider(
            base_url=settings.base_url, api_key=settings.api_key.get_secret_value()
        ),
        settings=OpenAIChatModelSettings(
            openai_reasoning_effort=settings.reasoning_effort,  # ty: ignore[invalid-argument-type]
            max_tokens=settings.max_tokens,
            timeout=settings.timeout,
        ),
    )
    return Agent(
        InstrumentedModel(
            model,
            InstrumentationSettings(
                tracer_provider=provider, include_content=True, version=6
            ),
        )
    )
