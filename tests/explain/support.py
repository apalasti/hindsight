"""The test game and a good answer, shared by the tests of the explainer."""

from collections.abc import Callable
from pathlib import Path

from pydantic_ai.messages import (
    ModelMessage,
    ModelRequest,
    ModelResponse,
    UserPromptPart,
)
from pydantic_ai.models.function import AgentInfo

PGN = Path(__file__).resolve().parents[2] / "data/explain/games/186802833334.pgn"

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
                    "moves": [{"san": "b5"}, {"san": "Bb3"}],
                },
            ],
        },
        {
            "id": "best",
            "heading": "Better: [7...g5](move:g5)",
            "blocks": [
                {"type": "text", "text": "[7...g5](move:g5) hits the bishop."},
                {
                    "type": "line",
                    "id": "best",
                    "label": "Best",
                    "moves": [{"san": "g5"}],
                },
            ],
        },
    ],
}


Reply = Callable[[list[ModelMessage], AgentInfo], ModelResponse]


def user_texts(messages: list[ModelMessage]) -> list[str]:
    return [
        p.content
        for m in messages
        if isinstance(m, ModelRequest)
        for p in m.parts
        if isinstance(p, UserPromptPart) and isinstance(p.content, str)
    ]
