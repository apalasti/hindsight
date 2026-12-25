"""Create what explain_move depends on."""

import logging
from collections.abc import Generator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import ConsoleSpanExporter, SimpleSpanProcessor
from pydantic_ai.models import Model

from hindsight.analysis.game import Game
from hindsight.analysis.maia import MODEL, Maia
from hindsight.llm import LlmSettings, make_model

log = logging.getLogger("hindsight.explain")


class SetupError(Exception):
    """The run cannot start: no API key, Stockfish does not start, or the Maia model does not load."""


def chat_model(settings: LlmSettings) -> Model:
    key = settings.api_key
    if not key:
        raise SetupError("HINDSIGHT_LLM_API_KEY is not set")
    return make_model(settings, key.get_secret_value())


def load_maia() -> Maia:
    try:
        return Maia()
    except Exception as e:  # onnxruntime raises its own types (NoSuchFile derives from Exception, not OSError)
        raise SetupError(f"cannot load the Maia model {MODEL}: {e}") from e


@contextmanager
def trace_file(traces: Path, game: Game, ply: int) -> Generator[TracerProvider]:
    """A TracerProvider that writes its spans to a new trace file."""
    path = traces / game.id / str(ply) / f"{datetime.now(UTC):%Y%m%dT%H%M%SZ}.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as spans_file:
        provider = TracerProvider()
        provider.add_span_processor(
            SimpleSpanProcessor(
                ConsoleSpanExporter(
                    out=spans_file,
                    formatter=lambda span: span.to_json(indent=None) + "\n",
                )
            )
        )
        log.info("trace: %s", path)
        try:
            yield provider
        finally:
            provider.shutdown()
