"""A PGN game with player-aware helpers."""

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Literal
from urllib.parse import urlparse

import chess
import chess.pgn

RESULTS = ("1-0", "0-1", "1/2-1/2")
UNKNOWN_DATE = "????.??.??"
NO_TIME_CONTROL = "-"

Color = Literal["white", "black"]


class IllegalPathError(Exception):
    """Raised when a move path is not legal from a position."""


def _url_id(value: str) -> str | None:
    if "://" not in value:
        return None
    segments = [s for s in urlparse(value).path.split("/") if s]
    return segments[-1] if segments else None


def _game_id(game: chess.pgn.Game) -> str:
    """Last path segment of the Link or Site URL, else a hash of the headers and moves."""
    for name in ("Link", "Site"):
        if segment := _url_id(game.headers.get(name, "")):
            return segment
    headers = "\n".join(f"{k}={v}" for k, v in game.headers.items())
    moves = " ".join(m.uci() for m in game.mainline_moves())
    return hashlib.sha256(f"{headers}\n{moves}".encode()).hexdigest()[:12]


def _rating(value: str | None) -> int | None:
    return int(value) if value and value.isdigit() else None


@dataclass
class Game:
    """A parsed game."""

    id: str
    player: str | None
    white: str
    black: str
    moves: list[chess.Move]
    start: chess.Board
    comments: list[str]
    white_elo: int | None = None
    black_elo: int | None = None
    url: str | None = None
    time_control: str = NO_TIME_CONTROL
    date: str = UNKNOWN_DATE
    result: str = "*"

    @classmethod
    def from_pgn(cls, path: str, player: str | None = None) -> Game:
        """Read a PGN file."""
        file = Path(path)
        with file.open() as handle:
            parsed = chess.pgn.read_game(handle)
        if parsed is None:
            raise ValueError(f"no game in {path}")
        if parsed.errors:
            raise ValueError(f"cannot parse {path}: {parsed.errors[0]}")

        nodes = list(parsed.mainline())
        headers = parsed.headers
        link = headers.get("Link", "")
        result = headers.get("Result", "*")
        return cls(
            id=_game_id(parsed),
            player=player,
            white=headers.get("White", "?"),
            black=headers.get("Black", "?"),
            moves=[node.move for node in nodes],
            start=parsed.board(),
            comments=[" ".join(node.comments) for node in nodes],
            white_elo=_rating(headers.get("WhiteElo")),
            black_elo=_rating(headers.get("BlackElo")),
            url=link if "://" in link else None,
            time_control=headers.get("TimeControl", NO_TIME_CONTROL),
            date=headers.get("Date", UNKNOWN_DATE),
            result=result if result in RESULTS else "*",
        )

    def _check(self, ply: int) -> None:
        if not 0 <= ply < len(self.moves):
            raise IndexError(
                f"ply {ply} is outside the game (0 to {len(self.moves) - 1})"
            )

    def board(self, ply: int) -> chess.Board:
        """Position before the move at ply."""
        if not 0 <= ply <= len(self.moves):
            raise IndexError(f"ply {ply} is outside the game (0 to {len(self.moves)})")
        board = self.start.copy()
        for move in self.moves[:ply]:
            board.push(move)
        return board

    def played(self, ply: int) -> str:
        """SAN of the move at ply."""
        self._check(ply)
        return self.board(ply).san(self.moves[ply])

    def sans(self) -> list[str]:
        """SAN of every move."""
        board = self.start.copy()
        out = []
        for move in self.moves:
            out.append(board.san(move))
            board.push(move)
        return out

    def move_label(self, ply: int) -> str:
        """Numbered SAN of the move at ply, like 7...b5 or 8.Bb3."""
        number = self.board(ply).fullmove_number
        dots = "." if self.color(ply) == "white" else "..."
        return f"{number}{dots}{self.played(ply)}"

    def color(self, ply: int) -> Color:
        """Side that moves at ply: white or black."""
        return "white" if self.board(ply).turn == chess.WHITE else "black"

    def elo(self, color: Color) -> int | None:
        """Rating of the white or black side."""
        return self.white_elo if color == "white" else self.black_elo

    def player_color(self, player: str | None) -> Color:
        """white or black: the side the named player has."""
        if not player:
            raise ValueError("no player set: cannot tell which side is the player")
        if player.casefold() == self.white.casefold():
            return "white"
        if player.casefold() == self.black.casefold():
            return "black"
        raise ValueError(
            f"player {player!r} is neither White ({self.white}) nor Black ({self.black})"
        )

    def mover(self, ply: int) -> str:
        """Return player or opponent for the move at ply."""
        return (
            "player"
            if self.color(ply) == self.player_color(self.player)
            else "opponent"
        )

    def clocks(self, ply: int) -> float | None:
        """Seconds left after the move at ply, from [%clk], or None."""
        self._check(ply)
        found = re.search(r"\[%clk\s+(\d+):(\d+):(\d+(?:\.\d+)?)\]", self.comments[ply])
        if not found:
            return None
        hours, minutes, seconds = found.groups()
        return int(hours) * 3600 + int(minutes) * 60 + float(seconds)

    def play(self, ply: int, path: list[str]) -> chess.Board:
        """Position after playing SAN moves from the position before ply."""
        board = self.board(ply)
        for index, san in enumerate(path):
            try:
                move = board.parse_san(san)
                if not move:
                    raise ValueError(san)
                board.push(move)
            except ValueError:
                legal = " ".join(board.san(m) for m in board.legal_moves) or "none"
                raise IllegalPathError(
                    f"move {index + 1} of the path, {san}, is illegal in {board.fen()}. Legal moves: {legal}"
                ) from None
        return board

    def ply_of(self, move_text: str, player: str | None) -> int:
        """Resolve 7, 7. or 7... to a ply."""
        found = re.fullmatch(r"\s*(\d+)(\.\.\.|\.)?\s*", move_text)
        if not found or int(found.group(1)) < 1:
            raise ValueError(
                f"cannot read move {move_text!r}: use 7 (player's move), 7. (White) or 7... (Black)"
            )

        number, dots = int(found.group(1)), found.group(2)
        if dots == ".":
            color = "white"
        elif dots == "...":
            color = "black"
        else:
            color = self.player_color(player)
        first = 2 * (self.start.fullmove_number - 1) + (
            0 if self.start.turn == chess.WHITE else 1
        )

        ply = 2 * (number - 1) + (0 if color == "white" else 1) - first
        if not 0 <= ply < len(self.moves):
            raise ValueError(
                f"move {move_text!r} is not in the game ({len(self.moves)} plies)"
            )
        return ply
