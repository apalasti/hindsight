import os
import shutil
from collections.abc import Callable
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from hindsight.api.app import create_app
from hindsight.explain.config import Config
from hindsight.explain.game import Game
from hindsight.explain.run import Outcome

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures/186802833334.pgn"


@pytest.fixture(autouse=True)
def clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in list(os.environ):
        if name.startswith("HINDSIGHT_EXPLAIN_") or name == "OLLAMA_API_KEY":
            monkeypatch.delenv(name)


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
        return TestClient(create_app(games, Config(player=player), explain))

    return make


@pytest.fixture
def client(make_client: Callable[[str | None], TestClient]) -> TestClient:
    return make_client("palastiandras")


type ExplainFn = Callable[[Game, int, Config], Outcome]


@pytest.fixture
def make_explain_client(games: Path) -> Callable[[ExplainFn], TestClient]:
    def make(explain_fn: ExplainFn) -> TestClient:
        return TestClient(
            create_app(games, Config(player="palastiandras"), explain_fn),
            raise_server_exceptions=False,
        )

    return make
