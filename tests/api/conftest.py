import os
import shutil
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from hindsight.analysis.game import Game
from hindsight.api.app import ExplainFn, app, get_config, get_explainer
from hindsight.config import Config
from hindsight.explain.run import Outcome
from tests.configs import make_config

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures/186802833334.pgn"


@pytest.fixture(autouse=True)
def clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in list(os.environ):
        if name.startswith("HINDSIGHT_") or name == "OLLAMA_API_KEY":
            monkeypatch.delenv(name)


@pytest.fixture(autouse=True)
def clean_overrides() -> Iterator[None]:
    yield
    app.dependency_overrides.clear()


@pytest.fixture
def games(tmp_path: Path) -> Path:
    folder = tmp_path / "games" / "186802833334"
    folder.mkdir(parents=True)
    shutil.copy(FIXTURE, folder / "game.pgn")
    return tmp_path / "games"


@pytest.fixture
def make_client(games: Path) -> Callable[[str | None], TestClient]:
    def explain(game: Game, ply: int, config: Config) -> Outcome:
        raise AssertionError("explain is not part of the review endpoint")

    def make(player: str | None = "palastiandras") -> TestClient:
        config = make_config(player, games=games)
        app.dependency_overrides[get_config] = lambda: config
        app.dependency_overrides[get_explainer] = lambda: explain
        return TestClient(app)

    return make


@pytest.fixture
def client(make_client: Callable[[str | None], TestClient]) -> TestClient:
    return make_client("palastiandras")


@pytest.fixture
def make_explain_client(games: Path) -> Callable[[ExplainFn], TestClient]:
    def make(explain_fn: ExplainFn) -> TestClient:
        config = make_config(games=games)
        app.dependency_overrides[get_config] = lambda: config
        app.dependency_overrides[get_explainer] = lambda: explain_fn
        return TestClient(app, raise_server_exceptions=False)

    return make
