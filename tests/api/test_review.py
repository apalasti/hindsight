import json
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


FIXTURES = Path(__file__).resolve().parents[1] / "fixtures/explanations"


def write_explanation(games: Path, name: str, **changes: object) -> None:
    data = json.loads((FIXTURES / "21.json").read_text())
    data.update(changes)
    folder = games / ID / "explanations"
    folder.mkdir(exist_ok=True)
    (folder / name).write_text(json.dumps(data))


def test_explanations_come_sorted_by_ply(client: TestClient, games: Path) -> None:
    write_explanation(games, "21.json")
    write_explanation(games, "13.json", id=f"{ID}:13:b5", ply=13, move="b5")
    explanations = client.get(f"/api/games/{ID}").json()["explanations"]
    assert [e["ply"] for e in explanations] == [13, 21]
    assert explanations[1] == json.loads((FIXTURES / "21.json").read_text())


def test_empty_explanations_folder_gives_none(client: TestClient, games: Path) -> None:
    (games / ID / "explanations").mkdir()
    assert client.get(f"/api/games/{ID}").json()["explanations"] == []


@pytest.mark.parametrize(
    ("name", "changes"),
    [
        ("21.json", {"game": "999"}),
        ("13.json", {}),
        ("200.json", {"ply": 200}),
        ("21.json", {"move": "a5"}),
        ("21.json", {"sections": None}),
        ("21.json", {"extra": 1}),
        ("x.json", {}),
        ("021.json", {}),
        ("21.txt", {}),
        ("-21.json", {}),
    ],
)
def test_broken_explanation_is_broken_file(
    client: TestClient, games: Path, name: str, changes: dict[str, object]
) -> None:
    write_explanation(games, name, **changes)
    assert_broken_explanation(client, name)


@pytest.mark.parametrize("extra", [{"note": "x"}, {"weak": True}])
def test_extra_field_on_a_line_move_is_broken_file(
    client: TestClient, games: Path, extra: dict[str, object]
) -> None:
    data = json.loads((FIXTURES / "21.json").read_text())
    line = data["sections"][0]["blocks"][-1]
    line["moves"][1].update(extra)
    write_explanation(games, "21.json", sections=data["sections"])
    assert_broken_explanation(client, "21.json")


def test_writer_temp_files_are_skipped(client: TestClient, games: Path) -> None:
    write_explanation(games, "21.json")
    write_explanation(games, ".21.json.k3j2h1.tmp")
    explanations = client.get(f"/api/games/{ID}").json()["explanations"]
    assert [e["ply"] for e in explanations] == [21]


def test_both_spellings_of_a_ply_are_broken_file(
    client: TestClient, games: Path
) -> None:
    write_explanation(games, "21.json")
    write_explanation(games, "021.json")
    assert_broken_explanation(client, "021.json")


def test_unparseable_explanation_is_broken_file(
    client: TestClient, games: Path
) -> None:
    folder = games / ID / "explanations"
    folder.mkdir()
    (folder / "21.json").write_text("not json")
    assert_broken_explanation(client, "21.json")


def assert_broken_explanation(client: TestClient, name: str) -> None:
    response = client.get(f"/api/games/{ID}")
    assert response.status_code == 500
    assert response.json()["detail"].startswith(f"{ID}/explanations/{name}: ")


def write_moments(games: Path, data: object) -> None:
    text = data if isinstance(data, str) else json.dumps(data)
    (games / ID / "moments.json").write_text(text)


def test_moments_come_sorted_by_ply(client: TestClient, games: Path) -> None:
    for ply, move in [(13, "b5"), (15, "d6"), (21, "Qc7"), (25, "Nh7")]:
        write_explanation(
            games, f"{ply}.json", id=f"{ID}:{ply}:{move}", ply=ply, move=move
        )
    write_moments(
        games,
        [
            {"ply": 25, "kind": "blunder"},
            {"ply": 13, "kind": "miss"},
            {"ply": 21, "kind": "tricky"},
            {"ply": 15, "kind": "mistake"},
        ],
    )
    moments = client.get(f"/api/games/{ID}").json()["moments"]
    assert moments == [
        {"ply": 13, "kind": "miss"},
        {"ply": 15, "kind": "mistake"},
        {"ply": 21, "kind": "tricky"},
        {"ply": 25, "kind": "blunder"},
    ]


@pytest.mark.parametrize(
    "moments",
    [
        [{"ply": 13, "kind": "miss"}],
        [{"ply": 200, "kind": "miss"}],
        [{"ply": 21, "kind": "good"}],
        [{"ply": 21}],
        [{"ply": 21, "kind": "miss", "extra": 1}],
        {"ply": 21, "kind": "miss"},
        [{"ply": 21, "kind": "miss"}, {"ply": 21, "kind": "blunder"}],
        "not json",
    ],
)
def test_broken_moments_is_broken_file(
    client: TestClient, games: Path, moments: object
) -> None:
    write_explanation(games, "21.json")
    write_moments(games, moments)
    response = client.get(f"/api/games/{ID}")
    assert response.status_code == 500
    assert response.json()["detail"].startswith(f"{ID}/moments.json: ")
