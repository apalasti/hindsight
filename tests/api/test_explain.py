import json
from collections.abc import Callable
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from hindsight.analysis.game import Game
from hindsight.api.app import ExplainFn
from hindsight.config import Config
from hindsight.explain.contract import Explanation
from hindsight.explain.run import Outcome, SetupError

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures/explanations"
type Make = Callable[[ExplainFn], TestClient]


def fixture_explanation(**changes: object) -> Explanation:
    data = json.loads((FIXTURES / "21.json").read_text()) | changes
    return Explanation.model_validate(data)


def scripted(
    outcome: Outcome | Exception, calls: list[tuple[str, int, str | None]]
) -> ExplainFn:
    def explain(game: Game, ply: int, config: Config) -> Outcome:
        calls.append((game.id, ply, config.player))
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    return explain


def ok(**changes: object) -> Outcome:
    return Outcome(fixture_explanation(**changes), [], Path("t"))


def test_200_writes_the_file_and_returns_the_explanation(
    make_explain_client: Make, games: Path
) -> None:
    folder = games / "186802833334" / "explanations"
    folder.mkdir()
    (folder / "21.json").write_text("old")
    calls: list[tuple[str, int, str | None]] = []
    client = make_explain_client(scripted(ok(), calls))

    response = client.post("/api/games/186802833334/explain", json={"ply": 21})

    assert response.status_code == 200
    assert response.json() == fixture_explanation().dump()
    assert json.loads((folder / "21.json").read_text()) == response.json()
    assert calls == [("186802833334", 21, "palastiandras")]
    assert client.get("/api/games/186802833334").status_code == 200


@pytest.mark.parametrize("id", ["999", "a.b"])
def test_404_when_there_is_no_game(make_explain_client: Make, id: str) -> None:
    calls: list[tuple[str, int, str | None]] = []
    client = make_explain_client(scripted(ok(), calls))

    response = client.post(f"/api/games/{id}/explain", json={"ply": 21})

    assert response.status_code == 404
    assert calls == []


@pytest.mark.parametrize("body", [{"ply": -1}, {"ply": "x"}, {}], ids=str)
def test_422_when_ply_is_not_a_game_move(
    make_explain_client: Make, body: dict[str, object]
) -> None:
    calls: list[tuple[str, int, str | None]] = []
    client = make_explain_client(scripted(ok(), calls))

    response = client.post("/api/games/186802833334/explain", json=body)

    assert response.status_code == 422
    assert calls == []


def test_422_at_the_first_ply_past_the_game(make_explain_client: Make) -> None:
    client = make_explain_client(scripted(ok(), []))
    url = "/api/games/186802833334/explain"
    count = len(client.get("/api/games/186802833334").json()["game"]["moves"])

    assert client.post(url, json={"ply": count}).status_code == 422
    assert client.post(url, json={"ply": count - 1}).status_code != 422


def test_502_when_no_attempt_parses_and_nothing_is_written(
    make_explain_client: Make, games: Path
) -> None:
    folder = games / "186802833334" / "explanations"
    folder.mkdir()
    (folder / "21.json").write_text("old bytes")
    calls: list[tuple[str, int, str | None]] = []
    client = make_explain_client(
        scripted(Outcome(None, ["bad ref", "no text"], Path("t")), calls)
    )

    response = client.post("/api/games/186802833334/explain", json={"ply": 21})

    assert response.status_code == 502
    body = response.json()
    assert isinstance(body["detail"], str)
    assert body["errors"] == ["bad ref", "no text"]
    assert (folder / "21.json").read_bytes() == b"old bytes"
    assert [p.name for p in folder.iterdir()] == ["21.json"]


def test_500_when_setup_fails(make_explain_client: Make) -> None:
    client = make_explain_client(
        scripted(SetupError("HINDSIGHT_LLM_API_KEY is not set"), [])
    )

    response = client.post("/api/games/186802833334/explain", json={"ply": 21})

    assert response.status_code == 500
    assert response.json() == {"detail": "HINDSIGHT_LLM_API_KEY is not set"}


@pytest.mark.parametrize(
    ("changes", "field"),
    [({"move": "Qd7"}, "move"), ({"ply": 20}, "ply"), ({"game": "1"}, "game")],
)
def test_500_when_the_result_does_not_match_the_request(
    make_explain_client: Make, games: Path, changes: dict, field: str
) -> None:
    client = make_explain_client(scripted(ok(**changes), []))

    response = client.post("/api/games/186802833334/explain", json={"ply": 21})

    assert response.status_code == 500
    assert field in response.json()["detail"]
    assert not (games / "186802833334" / "explanations").exists()
