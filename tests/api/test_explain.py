import json
from collections.abc import Callable
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from pydantic_ai import Agent
from pydantic_ai.messages import ModelMessage, ModelResponse, TextPart
from pydantic_ai.models.function import AgentInfo, FunctionModel

from hindsight.analysis.engine import EngineSettings
from hindsight.analysis.game import Game
from hindsight.api import app as api
from hindsight.api.app import ExplainFn, app, get_config, get_maia
from hindsight.explain import ExplainFailedError, Explanation
from tests.configs import make_config

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures/explanations"
type Make = Callable[[ExplainFn], TestClient]


def fixture_explanation(**changes: object) -> Explanation:
    data = json.loads((FIXTURES / "21.json").read_text()) | changes
    return Explanation.model_validate(data)


def scripted(
    outcome: Explanation | Exception, calls: list[tuple[str, int, str]]
) -> ExplainFn:
    def explain(game: Game, ply: int) -> Explanation:
        calls.append((game.id, ply, game.mover(ply)))
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    return explain


def test_200_writes_the_file_and_returns_the_explanation(
    make_explain_client: Make, games: Path
) -> None:
    folder = games / "186802833334" / "explanations"
    folder.mkdir()
    (folder / "21.json").write_text("old")
    calls: list[tuple[str, int, str]] = []
    client = make_explain_client(scripted(fixture_explanation(), calls))

    response = client.post("/api/games/186802833334/explain", json={"ply": 21})

    assert response.status_code == 200
    assert response.json() == fixture_explanation().model_dump()
    assert json.loads((folder / "21.json").read_text()) == response.json()
    assert calls == [("186802833334", 21, "player")]
    assert client.get("/api/games/186802833334").status_code == 200


@pytest.mark.parametrize("id", ["999", "a.b"])
def test_404_when_there_is_no_game(make_explain_client: Make, id: str) -> None:
    calls: list[tuple[str, int, str]] = []
    client = make_explain_client(scripted(fixture_explanation(), calls))

    response = client.post(f"/api/games/{id}/explain", json={"ply": 21})

    assert response.status_code == 404
    assert calls == []


@pytest.mark.parametrize("body", [{"ply": -1}, {"ply": "x"}, {}], ids=str)
def test_422_when_ply_is_not_a_game_move(
    make_explain_client: Make, body: dict[str, object]
) -> None:
    calls: list[tuple[str, int, str]] = []
    client = make_explain_client(scripted(fixture_explanation(), calls))

    response = client.post("/api/games/186802833334/explain", json=body)

    assert response.status_code == 422
    assert calls == []


def test_422_at_the_first_ply_past_the_game(make_explain_client: Make) -> None:
    client = make_explain_client(scripted(fixture_explanation(), []))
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
    calls: list[tuple[str, int, str]] = []
    client = make_explain_client(
        scripted(ExplainFailedError(["bad ref", "no text"]), calls)
    )

    response = client.post("/api/games/186802833334/explain", json={"ply": 21})

    assert response.status_code == 502
    body = response.json()
    assert isinstance(body["detail"], str)
    assert body["errors"] == ["bad ref", "no text"]
    assert (folder / "21.json").read_bytes() == b"old bytes"
    assert [p.name for p in folder.iterdir()] == ["21.json"]


@pytest.mark.parametrize(
    ("changes", "field"),
    [({"move": "Qd7"}, "move"), ({"ply": 20}, "ply"), ({"game": "1"}, "game")],
)
def test_500_when_the_result_does_not_match_the_request(
    make_explain_client: Make, games: Path, changes: dict, field: str
) -> None:
    client = make_explain_client(scripted(fixture_explanation(**changes), []))

    response = client.post("/api/games/186802833334/explain", json={"ply": 21})

    assert response.status_code == 500
    assert field in response.json()["detail"]
    assert not (games / "186802833334" / "explanations").exists()


def fail(*args: object) -> None:
    raise AssertionError("must not be created")


def test_an_overridden_explainer_creates_no_engine_and_no_maia(
    make_explain_client: Make, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(api, "Engine", fail)
    monkeypatch.setattr(api, "Maia", fail)
    api._cached_maia.cache_clear()
    client = make_explain_client(scripted(fixture_explanation(), []))

    response = client.post("/api/games/186802833334/explain", json={"ply": 21})

    assert response.status_code == 200


def test_a_failed_maia_load_is_tried_again(monkeypatch: pytest.MonkeyPatch) -> None:
    loads = iter([RuntimeError("no model"), "maia"])

    def load() -> object:
        loaded = next(loads)
        if isinstance(loaded, Exception):
            raise loaded
        return loaded

    monkeypatch.setattr(api, "Maia", load)
    api._cached_maia.cache_clear()
    with pytest.raises(RuntimeError, match="no model"):
        get_maia()
    assert get_maia() == "maia"
    assert get_maia() == "maia"
    api._cached_maia.cache_clear()


def test_404_for_an_unknown_game_creates_no_trace_file(
    games: Path, tmp_path: Path
) -> None:
    config = make_config(
        games=games, engine=EngineSettings(cache=tmp_path / "cache.json")
    )
    llm = config.llm.model_copy(update={"api_key": SecretStr("test-key")})
    config = config.model_copy(update={"llm": llm, "traces": tmp_path / "traces"})
    app.dependency_overrides[get_config] = lambda: config
    app.dependency_overrides[get_maia] = lambda: None
    client = TestClient(app)

    response = client.post("/api/games/999/explain", json={"ply": 21})

    assert response.status_code == 404
    assert not (tmp_path / "traces").exists()


def test_the_explainer_runs_the_agent_and_writes_a_trace(
    games: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    sections = fixture_explanation().model_dump(mode="json")["sections"]

    def reply(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        return ModelResponse(parts=[TextPart(json.dumps({"sections": sections}))])

    monkeypatch.setattr(
        api,
        "make_agent",
        lambda *_: Agent(FunctionModel(reply, model_name="scripted")),
    )
    config = make_config(
        games=games, engine=EngineSettings(cache=tmp_path / "cache.json")
    ).model_copy(update={"traces": tmp_path / "traces"})
    app.dependency_overrides[get_config] = lambda: config
    app.dependency_overrides[get_maia] = lambda: None
    client = TestClient(app)

    response = client.post("/api/games/186802833334/explain", json={"ply": 21})

    assert response.status_code == 200
    assert response.json()["id"] == "186802833334:21:Qc7"
    folder = games / "186802833334" / "explanations"
    assert [p.name for p in folder.iterdir()] == ["21.json"]
    assert len(list((tmp_path / "traces/186802833334/21").iterdir())) == 1
