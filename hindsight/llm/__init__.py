"""The chat model: its settings and how to build it."""

from dataclasses import dataclass

from pydantic_ai.models import Model
from pydantic_ai.models.openai import OpenAIChatModel, OpenAIChatModelSettings
from pydantic_ai.providers.ollama import OllamaProvider


@dataclass(frozen=True)
class LlmSettings:
    model: str
    base_url: str
    reasoning_effort: str = "high"
    max_tokens: int = 32000
    timeout: int = 900


def make_model(settings: LlmSettings, key: str) -> Model:
    """The chat model for the settings, with its request settings."""
    return OpenAIChatModel(
        settings.model,
        provider=OllamaProvider(base_url=settings.base_url, api_key=key),
        settings=OpenAIChatModelSettings(
            openai_reasoning_effort=settings.reasoning_effort,  # type: ignore[typeddict-item]
            max_tokens=settings.max_tokens,
            timeout=settings.timeout,
        ),
    )
