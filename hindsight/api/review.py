"""The review endpoint's data: one game folder read into a Review."""

import re
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, TypeAdapter, ValidationError
from pydantic.alias_generators import to_camel

from hindsight.explain.contract import Explanation
from hindsight.explain.game import Color, Game

Result = Literal["1-0", "0-1", "1/2-1/2", "*"]
Kind = Literal["miss", "blunder", "mistake", "tricky"]


class GameNotFoundError(Exception):
    """The id is malformed or the game folder has no game.pgn."""


class BrokenFileError(Exception):
    """A file of the game cannot be used."""

    def __init__(self, file: str, reason: str) -> None:
        super().__init__(f"{file}: {reason}")
        self.file = file
        self.reason = reason


class Camel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class Side(Camel):
    name: str
    rating: int | None


class Move(Camel):
    san: str
    clock: float | None


class ReviewGame(Camel):
    id: str
    url: str | None
    white: Side
    black: Side
    player: Color
    time_control: str
    date: str
    result: Result
    moves: list[Move]


class Moment(Camel):
    model_config = ConfigDict(
        alias_generator=to_camel, populate_by_name=True, extra="forbid"
    )

    ply: int
    kind: Kind


class Review(Camel):
    game: ReviewGame
    moments: list[Moment]
    explanations: list[dict[str, Any]]


def game_folder(games: Path, id: str) -> Path:
    """The folder of a game; raise GameNotFoundError if id is bad or game.pgn is missing."""
    folder = games / id
    if not re.fullmatch(r"[A-Za-z0-9]+", id) or not (folder / "game.pgn").is_file():
        raise GameNotFoundError(id)
    return folder


def load_game(folder: Path, id: str, player: str | None) -> tuple[Game, Color]:
    """Read game.pgn in the folder; raise BrokenFileError if it cannot be used."""
    try:
        game = Game.from_pgn(str(folder / "game.pgn"), player)
        return game, game.player_color(player)
    except (OSError, UnicodeDecodeError, ValueError) as error:
        raise BrokenFileError(f"{id}/game.pgn", str(error)) from None


def load_review(games: Path, id: str, player: str | None) -> Review:
    """Read games/<id>/game.pgn into a Review."""
    folder = game_folder(games, id)
    game, color = load_game(folder, id, player)
    moves = [
        Move(san=san, clock=game.clocks(ply)) for ply, san in enumerate(game.sans())
    ]
    explanations = load_explanations(games / id / "explanations", id, game)
    return Review(
        game=ReviewGame(
            id=id,
            url=game.url,
            white=Side(name=game.white, rating=game.white_elo),
            black=Side(name=game.black, rating=game.black_elo),
            player=color,
            time_control=game.time_control,
            date=game.date,
            result=game.result,
            moves=moves,
        ),
        moments=load_moments(
            games / id / "moments.json", id, {e["ply"] for e in explanations}
        ),
        explanations=explanations,
    )


def load_moments(path: Path, id: str, explained: set[int]) -> list[Moment]:
    """Read moments.json, sorted by ply."""
    if not path.is_file():
        return []
    file = f"{id}/moments.json"
    try:
        moments = TypeAdapter(list[Moment]).validate_json(path.read_text())
    except (OSError, UnicodeDecodeError) as error:
        raise BrokenFileError(file, str(error)) from None
    except ValidationError as error:
        reason = " ".join(str(error).splitlines()[:3])
        raise BrokenFileError(file, reason) from None
    seen: set[int] = set()
    for moment in moments:
        if moment.ply in seen:
            raise BrokenFileError(file, f"two moments at ply {moment.ply}")
        seen.add(moment.ply)
        if moment.ply not in explained:
            raise BrokenFileError(
                file, f"moment at ply {moment.ply} has no explanation"
            )
    return sorted(moments, key=lambda m: m.ply)


def load_explanations(folder: Path, id: str, game: Game) -> list[dict[str, Any]]:
    """Read explanations/<ply>.json, sorted by ply."""
    if not folder.is_dir():
        return []
    sans = game.sans()
    found: list[Explanation] = []
    for path in sorted(folder.glob("*.json")):
        file = f"{id}/explanations/{path.name}"
        if not path.stem.isdecimal():
            raise BrokenFileError(file, "file name is not <ply>.json")
        try:
            explanation = Explanation.model_validate_json(path.read_text())
        except (OSError, UnicodeDecodeError) as error:
            raise BrokenFileError(file, str(error)) from None
        except ValidationError as error:
            reason = " ".join(str(error).splitlines()[:3])
            raise BrokenFileError(file, reason) from None
        ply = explanation.ply
        if explanation.game != id:
            raise BrokenFileError(file, f"game {explanation.game} is not {id}")
        if ply != int(path.stem):
            raise BrokenFileError(file, f"ply {ply} does not match the file name")
        if ply not in range(len(sans)):
            raise BrokenFileError(file, f"ply {ply} is not a game move")
        if explanation.move != sans[ply]:
            raise BrokenFileError(
                file,
                f"move {explanation.move} is not the game move at ply {ply} ({sans[ply]})",
            )
        found.append(explanation)
    return [e.dump() for e in sorted(found, key=lambda e: e.ply)]
