"""The trace files of the explainer runs."""

import logging
from collections.abc import Generator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import ConsoleSpanExporter, SimpleSpanProcessor

from hindsight.analysis.game import Game

log = logging.getLogger(__name__)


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
