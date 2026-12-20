import asyncio
import json
from pathlib import Path

import pytest

from hindsight.analysis.game import Game
from hindsight.explain.config import Config
from hindsight.explain.loop import ParseError
from hindsight.explain.parse import ExplainParser

PGN = Path(__file__).resolve().parents[2] / "data/explain/games/186802833334.pgn"
CONFIG = Config(player="palastiandras")

pytestmark = pytest.mark.skipif(not PGN.exists(), reason="test game missing")

OUTPUT = {
    "sections": [
        {
            "id": "played",
            "heading": "What you played: [7...b5](move:b5)",
            "blocks": [
                {
                    "type": "text",
                    "text": "[7...b5](move:b5) attacks the [c4](sq:c4) bishop.",
                },
                {
                    "type": "line",
                    "id": "game",
                    "label": "The game",
                    "moves": [{"san": "b5"}, {"san": "Bb3", "note": "back"}],
                },
            ],
        }
    ],
}


def parser() -> ExplainParser:
    return ExplainParser(Game.from_pgn(str(PGN), "palastiandras"), 13, CONFIG)


def errors(output: str) -> list[str]:
    with pytest.raises(ParseError) as e:
        asyncio.run(parser().parse(output))
    return e.value.errors


def test_fixed_fields_and_contract_order():
    data = asyncio.run(
        parser().parse("```json\n" + json.dumps(OUTPUT) + "\n```")
    ).dump()
    assert list(data) == [
        "v",
        "id",
        "game",
        "ply",
        "move",
        "side",
        "sections",
        "by",
    ]
    assert (data["v"], data["id"], data["move"], data["side"]) == (
        1,
        "186802833334:13:b5",
        "b5",
        "player",
    )
    assert data["by"] == {
        "model": CONFIG.model,
        "engine": "stockfish",
        "depth": CONFIG.depth,
    }
    assert data["sections"] == OUTPUT["sections"]


def test_not_json():
    assert errors("Here is my answer: {sect")[0].startswith(
        "the answer is not valid JSON"
    )


def test_not_an_object():
    assert errors("[1]") == [
        'the answer is not a JSON object; want {"sections": [...]}'
    ]


def test_unknown_top_level_field():
    assert errors(json.dumps({**OUTPUT, "claims": []})) == [
        "unknown top-level field 'claims': output only \"sections\" (the other fields are set by code)"
    ]


def test_shape_errors_name_their_place():
    bad = {
        "sections": [{"id": "a", "heading": ["x"], "blocks": [{"type": "pic"}]}],
    }
    found = errors(json.dumps(bad))
    assert any(e.startswith("sections[0].heading:") for e in found)
    assert any(e.startswith("sections[0].blocks[0]:") and "'pic'" in e for e in found)


def test_unknown_block_field():
    bad = json.loads(json.dumps(OUTPUT))
    bad["sections"][0]["blocks"][0]["extra"] = 1
    assert any("blocks[0].text.extra" in e for e in errors(json.dumps(bad)))


def test_duplicate_ids():
    bad = json.loads(json.dumps(OUTPUT))
    bad["sections"].append(json.loads(json.dumps(bad["sections"][0])))
    (found,) = errors(json.dumps(bad))
    assert "section ids must be unique" in found


def test_only_text_and_line_blocks():
    bad = json.loads(json.dumps(OUTPUT))
    bad["sections"][0]["blocks"].append({"type": "steps", "steps": ["a"]})
    assert any("'steps'" in e for e in errors(json.dumps(bad)))
