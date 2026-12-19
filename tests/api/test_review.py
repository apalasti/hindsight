from collections.abc import Callable
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ID = "186802833334"
PGN_TAGS = '[White "a"]\n[Black "b"]\n[Result "*"]\n'


def test_review_shape(client: TestClient) -> None:
    response = client.get(f"/api/games/{ID}")
    assert response.status_code == 200
    body = response.json()
    game = body["game"]
    assert game["id"] == ID
    assert game["url"] == "https://www.chess.com/game/live/186802833334"
    assert game["white"] == {"name": "Nice66_Come", "rating": 1486}
    assert game["black"] == {"name": "palastiandras", "rating": 1466}
    assert game["player"] == "black"
    assert game["timeControl"] == "900+10"
    assert game["date"] == "2026.11.08"
    assert game["result"] == "1-0"
    assert len(game["moves"]) == 71
    assert game["moves"][0] == {"san": "e4", "clock": 909.1}
    assert game["moves"][13] == {"san": "b5", "clock": 908.0}
    assert game["moves"][-1] == {"san": "Rd8#", "clock": 286.2}
    assert body["moments"] == []
    assert body["explanations"] == []
    assert set(game) == {
        "id",
        "url",
        "white",
        "black",
        "player",
        "timeControl",
        "date",
        "result",
        "moves",
    }


def test_player_match_ignores_case_and_picks_side(
    make_client: Callable[[str | None], TestClient],
) -> None:
    assert (
        make_client("PALASTIANDRAS").get(f"/api/games/{ID}").json()["game"]["player"]
        == "black"
    )
    assert (
        make_client("Nice66_Come").get(f"/api/games/{ID}").json()["game"]["player"]
        == "white"
    )


def test_missing_clock_rating_and_link_are_null(
    client: TestClient, games: Path
) -> None:
    (games / ID / "game.pgn").write_text(
        '[White "palastiandras"]\n[Black "b"]\n[Result "0-1"]\n\n1. e4 e5 0-1\n'
    )
    game = client.get(f"/api/games/{ID}").json()["game"]
    assert game["url"] is None
    assert game["white"]["rating"] is None
    assert game["black"]["rating"] is None
    assert [m["clock"] for m in game["moves"]] == [None, None]


@pytest.mark.parametrize("id", ["999", "a-b", "a_b", ".."])
def test_not_found(client: TestClient, id: str) -> None:
    assert client.get(f"/api/games/{id}").status_code == 404


def test_folder_without_pgn_is_not_found(client: TestClient, games: Path) -> None:
    (games / "empty").mkdir()
    assert client.get("/api/games/empty").status_code == 404


def test_illegal_move_is_broken_file(client: TestClient, games: Path) -> None:
    (games / ID / "game.pgn").write_text(f"{PGN_TAGS}\n1. e4 e4 *\n")
    assert_broken(client)


def test_empty_file_is_broken_file(client: TestClient, games: Path) -> None:
    (games / ID / "game.pgn").write_text("")
    assert_broken(client)


def test_no_player_is_broken_file(
    make_client: Callable[[str | None], TestClient],
) -> None:
    assert_broken(make_client(None), "no player set")


def test_stranger_is_broken_file(
    make_client: Callable[[str | None], TestClient],
) -> None:
    assert_broken(make_client("someone"), "neither White")


def assert_broken(client: TestClient, reason: str = "") -> None:
    response = client.get(f"/api/games/{ID}")
    assert response.status_code == 500
    detail = response.json()["detail"]
    assert detail.startswith(f"{ID}/game.pgn: ")
    assert reason in detail
