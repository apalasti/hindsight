import json
from pathlib import Path
from typing import cast

import pytest
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from pydantic_ai.messages import ModelMessage, ModelResponse, TextPart
from pydantic_ai.models.function import AgentInfo, FunctionModel

from hindsight.analysis.engine import Engine, EngineSettings
from hindsight.analysis.game import Game
from hindsight.analysis.maia import Maia
from hindsight.explain import ExplainSettings, setup
from hindsight.explain.run import explain_move
from hindsight.llm import LlmSettings
from tests.explain.test_cli import OUTPUT, PGN, STOCKFISH

pytestmark = pytest.mark.skipif(
    STOCKFISH is None or not PGN.exists(), reason="stockfish or test game missing"
)


def good(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
    return ModelResponse(parts=[TextPart(json.dumps(OUTPUT))])


def test_explain_move_uses_the_given_provider(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        setup, "make_model", lambda *_: FunctionModel(good, model_name="scripted")
    )
    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    settings = EngineSettings(
        stockfish=STOCKFISH or "stockfish", depth=8, cache=tmp_path / "cache.json"
    )
    game = Game.from_pgn(str(PGN), "palastiandras")
    before = set(tmp_path.rglob("*"))

    with Engine(settings) as engine:
        outcome = explain_move(
            game,
            13,
            ExplainSettings(),
            LlmSettings(model="scripted", base_url="http://x/v1", api_key="k"),
            engine,
            cast(Maia, None),
            provider,
        )
        assert set(tmp_path.rglob("*")) == before

    assert outcome.explanation is not None
    assert (outcome.explanation.by.model, outcome.explanation.by.depth) == (
        "scripted",
        8,
    )
    spans = {span.name: span for span in exporter.get_finished_spans()}
    assert spans["explain"].attributes["model"] == "scripted"
    with provider.get_tracer("test").start_as_current_span("after"):
        pass
    assert exporter.get_finished_spans()[-1].name == "after"
