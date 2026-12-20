"""The only Stockfish wrapper."""

import json
import logging
import math
import os
import threading
from dataclasses import dataclass
from pathlib import Path
from types import TracebackType
from typing import Self

import chess
import chess.engine

from hindsight.analysis.game import San

CLAMP = 1000
MATE_CP = 2000
JUDGE_LINES = 3

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class EngineSettings:
    stockfish: str = "stockfish"
    depth: int = 18
    threads: int = 2
    cache: Path = Path("data/explain/engine-cache.json")


@dataclass(frozen=True)
class Line:
    """One engine line, score from White's view."""

    cp: int | None
    mate: int | None
    uci: list[str]
    san: list[San]


@dataclass(frozen=True)
class Judgement:
    """Verdict on a played move against the engine's best."""

    best: San
    drop: float


def win_chance(cp: float) -> float:
    """Lichess win chance in win points (0 to 100) for a centipawn score."""
    cp = max(-CLAMP, min(CLAMP, cp))
    return 50 + 50 * (2 / (1 + math.exp(-0.00368208 * cp)) - 1)


def score_text(line: Line) -> str:
    """Score from White's view as text: +0.35, #3 (White mates) or -#2 (Black mates)."""
    if line.mate is not None:
        return f"#{line.mate}" if line.mate > 0 else f"-#{-line.mate}"
    return f"{(line.cp or 0) / 100:+.2f}"


def _capped_cp(cp: int | None, mate: int | None) -> int:
    """White-view centipawns, with mates held at MATE_CP so they stay comparable."""
    if mate is not None:
        return MATE_CP if mate > 0 else -MATE_CP
    return max(-MATE_CP, min(MATE_CP, cp or 0))


def _score(info: chess.engine.InfoDict) -> dict:
    white = info["score"].white()
    return {"cp": white.score(), "mate": white.mate()}


def _read_cache(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text())
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        log.warning("ignoring unreadable engine cache %s: %s", path, error)
        return {}
    if not isinstance(data, dict):
        log.warning("ignoring engine cache %s: not a JSON object", path)
        return {}
    return data


class Engine:
    """Thread-safe Stockfish with a disk cache keyed by FEN, depth and multipv."""

    def __init__(self, settings: EngineSettings = EngineSettings()) -> None:
        self.settings = settings
        self.depth = settings.depth
        self._lock = threading.Lock()
        self._engine: chess.engine.SimpleEngine | None = None
        self._cache: dict = _read_cache(settings.cache)
        self._dirty = settings.cache.exists() and not self._cache

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self.close()

    def close(self) -> None:
        """Stop Stockfish and save the cache."""
        with self._lock:
            if self._engine is not None:
                self._engine.quit()
                self._engine = None
            self._save()

    def _save(self) -> None:
        if not self._dirty:
            return
        self.settings.cache.parent.mkdir(parents=True, exist_ok=True)
        self._cache = {**_read_cache(self.settings.cache), **self._cache}
        tmp = self.settings.cache.with_name(
            f"{self.settings.cache.name}.{os.getpid()}.tmp"
        )
        tmp.write_text(json.dumps(self._cache))
        tmp.replace(self.settings.cache)
        self._dirty = False

    def _analyse(
        self,
        key: str,
        board: chess.Board,
        multipv: int,
        root_moves: list[chess.Move] | None,
    ) -> list:
        with self._lock:
            if key not in self._cache:
                if self._engine is None:
                    self._engine = chess.engine.SimpleEngine.popen_uci(
                        self.settings.stockfish
                    )
                    self._engine.configure(
                        {"Threads": self.settings.threads, "Hash": 256}
                    )
                infos = self._engine.analyse(
                    board,
                    chess.engine.Limit(depth=self.depth),
                    multipv=multipv,
                    root_moves=root_moves,
                )
                self._cache[key] = [
                    {**_score(i), "pv": [m.uci() for m in i.get("pv", [])]}
                    for i in infos
                    if "score" in i
                ]
                self._dirty = True
            return self._cache[key]

    def lines(self, board: chess.Board, n: int) -> list[Line]:
        """Top lines for the side to move."""
        if board.is_game_over():
            return []
        raw = self._analyse(f"{board.fen()}|{self.depth}|{n}", board, n, None)
        out = []
        for entry in raw:
            if not entry["pv"]:
                continue
            moves = [chess.Move.from_uci(u) for u in entry["pv"]]
            san, walk = [], board.copy()
            for move in moves:
                san.append(San(walk.san(move)))
                walk.push(move)
            out.append(Line(entry["cp"], entry["mate"], entry["pv"], san))
        return out

    def _pair(
        self, board: chess.Board, top: chess.Move, move: chess.Move
    ) -> dict[str, dict]:
        """Both moves scored in one MultiPV search, so they share one tree and one hash."""
        key = f"{board.fen()}|{self.depth}|pair:{top.uci()},{move.uci()}"
        raw = self._analyse(key, board, 2, [top, move])
        return {entry["pv"][0]: entry for entry in raw if entry["pv"]}

    def judge(self, board: chess.Board, move: San) -> Judgement:
        """Compare a move with Stockfish's top choice in a fixed-width MultiPV search."""
        chosen = board.parse_san(move)
        if not chosen or chosen not in board.legal_moves:
            raise ValueError(f"{move} is not legal in {board.fen()}")
        lines = self.lines(board, JUDGE_LINES)
        if not lines:
            raise ValueError(f"no engine line in {board.fen()}")

        top = lines[0]
        sign = 1 if board.turn == chess.WHITE else -1
        best = {"cp": top.cp, "mate": top.mate}
        played = next(
            (
                {"cp": ln.cp, "mate": ln.mate}
                for ln in lines
                if ln.uci[0] == chosen.uci()
            ),
            None,
        )
        if played is None:
            pair = self._pair(board, chess.Move.from_uci(top.uci[0]), chosen)
            played = pair.get(chosen.uci())
            if played is None:
                walk = board.copy()
                walk.push(chosen)
                played = self._after(walk)
            paired_top = pair.get(top.uci[0])
            if paired_top and sign * _capped_cp(
                paired_top["cp"], paired_top["mate"]
            ) > sign * _capped_cp(top.cp, top.mate):
                best = paired_top
        best_cp = sign * _capped_cp(best["cp"], best["mate"])
        played_cp = sign * _capped_cp(played["cp"], played["mate"])
        drop = max(0.0, win_chance(max(best_cp, played_cp)) - win_chance(played_cp))

        return Judgement(
            best=San(board.san(chess.Move.from_uci(top.uci[0]))),
            drop=round(drop, 1),
        )

    def _after(self, board: chess.Board) -> dict:
        if board.is_checkmate():
            return {"cp": None, "mate": 1 if board.turn == chess.BLACK else -1}
        if board.is_game_over():
            return {"cp": 0, "mate": None}
        line = self.lines(board, 1)[0]
        return {"cp": line.cp, "mate": line.mate}
