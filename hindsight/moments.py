"""Pick the Moments of a game by rule."""

import logging
from dataclasses import dataclass
from typing import Literal, TypedDict

from hindsight.explain.config import Config
from hindsight.explain.engine import Engine
from hindsight.explain.game import Game
from hindsight.maia import Maia

Kind = Literal["miss", "blunder", "mistake", "tricky"]


class Moment(TypedDict):
    ply: int
    kind: Kind


BLUNDER = 15
MISTAKE = 10
TRICKY_DROP = 5
TRAP_DROP = 10
MISS_OPPONENT_DROP = 10
TRAP_ODDS = 0.5
TOP_MASS = 0.9
CAP = 6
MULTIPV = 3
FILL_ORDER: tuple[Kind, ...] = ("miss", "blunder", "tricky", "mistake")

log = logging.getLogger("hindsight.moments")


@dataclass(frozen=True)
class _Candidate:
    ply: int
    kind: Kind
    drop: float
    odds: float = 0.0
    fell: bool = False


def pick_moments(
    game: Game, engine: Engine | None = None, maia: Maia | None = None
) -> list[Moment]:
    """Moments of the Player's moves, at most CAP, sorted by ply."""
    if game.white_elo is None or game.black_elo is None:
        raise ValueError("both ratings are needed in the PGN to pick Moments")
    if engine is None:
        config = Config.load(None)
        with Engine.from_config(config) as owned:
            return pick_moments(game, owned, maia)
    if maia is None:
        maia = Maia()

    drops = [
        engine.judge(game.board(ply), move, MULTIPV).drop
        for ply, move in enumerate(game.moves)
    ]
    candidates = []
    for ply in range(len(game.moves)):
        if game.mover(ply) != "player":
            continue
        candidate, odds = _classify(game, engine, maia, drops, ply)
        log.debug(
            "ply %d: drop %.1f, trap odds %s, %s",
            ply,
            drops[ply],
            "n/a" if odds is None else f"{odds:.2f}",
            candidate.kind if candidate else "-",
        )
        if candidate:
            candidates.append(candidate)

    chosen: list[_Candidate] = []
    for kind in FILL_ORDER:
        pool = [c for c in candidates if c.kind == kind]
        if kind == "tricky":
            pool.sort(key=lambda c: (not c.fell, -c.odds, c.ply))
        else:
            pool.sort(key=lambda c: (-c.drop, c.ply))
        chosen += pool[: CAP - len(chosen)]
    return [{"ply": c.ply, "kind": c.kind} for c in sorted(chosen, key=lambda c: c.ply)]


def _classify(
    game: Game, engine: Engine, maia: Maia, drops: list[float], ply: int
) -> tuple[_Candidate | None, float | None]:
    drop = drops[ply]
    if ply >= 1 and drops[ply - 1] >= MISS_OPPONENT_DROP and drop >= MISTAKE:
        return _Candidate(ply, "miss", drop), None
    if drop >= BLUNDER:
        return _Candidate(ply, "blunder", drop), None
    if drop >= MISTAKE:
        return _Candidate(ply, "mistake", drop), None
    if drop >= TRICKY_DROP:
        return None, None
    odds, dropping = _trap_odds(game, engine, maia, ply)
    if odds < TRAP_ODDS:
        return None, odds
    reply = game.moves[ply + 1].uci() if ply + 1 < len(game.moves) else None
    return _Candidate(ply, "tricky", drop, odds, reply in dropping), odds


def _trap_odds(
    game: Game, engine: Engine, maia: Maia, ply: int
) -> tuple[float, set[str]]:
    after = game.board(ply + 1)
    if after.is_game_over():
        return 0.0, set()
    player_color = game.color(ply)
    opponent_color = "black" if player_color == "white" else "white"
    probs = maia(
        after, self_elo=game.elo(opponent_color), oppo_elo=game.elo(player_color)
    )

    odds, mass, dropping = 0.0, 0.0, set()
    for uci, prob in sorted(probs.items(), key=lambda item: -item[1]):
        if mass >= TOP_MASS:
            break
        mass += prob
        move = next(m for m in after.legal_moves if m.uci() == uci)
        if engine.judge(after, move, MULTIPV).drop >= TRAP_DROP:
            odds += prob
            dropping.add(uci)
    return odds, dropping
