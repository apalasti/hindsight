import json
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from fastapi.testclient import TestClient

Make = Callable[[str | None], TestClient]


def test_post_appends_one_line_per_send(make_client: Make, games: Path) -> None:
    client = make_client("palastiandras")
    before = datetime.now(UTC)
    first = client.post(
        "/api/games/186802833334/feedback",
        json={"text": "  why Nf3?\n", "ply": 13, "explanation": "x-13"},
    )
    after = datetime.now(UTC)
    assert first.status_code == 204
    lines = (games / "186802833334/feedback.jsonl").read_text().splitlines()
    assert len(lines) == 1
    record = json.loads(lines[0])
    assert list(record) == ["at", "text", "ply", "explanation"]
    assert record["text"] == "why Nf3?"
    assert record["ply"] == 13
    assert record["explanation"] == "x-13"
    at = datetime.fromisoformat(record["at"])
    assert at.utcoffset() == UTC.utcoffset(None)
    assert before <= at <= after

    second = client.post(
        "/api/games/186802833334/feedback",
        json={"text": "ünï", "ply": None, "explanation": None},
    )
    assert second.status_code == 204
    lines = (games / "186802833334/feedback.jsonl").read_text().splitlines()
    assert len(lines) == 2
    last = json.loads(lines[1])
    assert (last["text"], last["ply"], last["explanation"]) == ("ünï", None, None)


def test_unknown_or_malformed_game_is_404(make_client: Make, games: Path) -> None:
    client = make_client("palastiandras")
    body = {"text": "hi", "ply": None, "explanation": None}
    assert client.post("/api/games/999/feedback", json=body).status_code == 404
    assert client.post("/api/games/a.b/feedback", json=body).status_code == 404
    assert not (games / "999").exists()
    assert not list(games.rglob("feedback.jsonl"))


def test_empty_text_is_422(make_client: Make, games: Path) -> None:
    client = make_client("palastiandras")
    url = "/api/games/186802833334/feedback"
    rest = {"ply": None, "explanation": None}
    assert client.post(url, json={"text": "", **rest}).status_code == 422
    assert client.post(url, json={"text": "  \n", **rest}).status_code == 422
    assert client.post(url, json=rest).status_code == 422
    assert not list(games.rglob("feedback.jsonl"))
