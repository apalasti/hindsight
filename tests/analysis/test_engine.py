import json
import shutil
from pathlib import Path

import chess
import pytest

from hindsight.analysis.engine import (
    Engine,
    EngineSettings,
    win_chance,
)
from hindsight.analysis.game import San

STOCKFISH = shutil.which("stockfish")
needs_stockfish = pytest.mark.skipif(STOCKFISH is None, reason="stockfish missing")


def test_win_chance() -> None:
    assert win_chance(0) == pytest.approx(50)
    assert win_chance(1000) == win_chance(5000)
    assert win_chance(-1000) == win_chance(-5000)
    assert win_chance(1000) == pytest.approx(97.55, abs=0.01)
    assert win_chance(100) + win_chance(-100) == pytest.approx(100)


@needs_stockfish
def test_lines_and_cache(tmp_path: Path) -> None:
    cache = tmp_path / "sub" / "engine.json"
    board = chess.Board()
    with Engine(
        EngineSettings(
            stockfish=STOCKFISH or "stockfish", depth=8, threads=1, cache=cache
        )
    ) as engine:
        lines = engine.lines(board, 3)
    assert len(lines) == 3
    assert all(
        ln.cp is not None and ln.uci and len(ln.uci) == len(ln.san) for ln in lines
    )
    assert board.san(chess.Move.from_uci(lines[0].uci[0])) == lines[0].san[0]
    assert cache.exists()
    assert any(key.endswith("|8|3") for key in json.loads(cache.read_text()))

    reused = Engine(
        EngineSettings(
            stockfish="/nonexistent/stockfish", depth=8, threads=1, cache=cache
        )
    )
    assert reused.lines(board, 3) == lines
    reused.close()


@pytest.mark.parametrize("content", [b"{not json", b"[1, 2]", b"\xff\xfe"])
def test_corrupt_cache_is_empty_and_overwritten(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, content: bytes
) -> None:
    cache = tmp_path / "engine.json"
    cache.write_bytes(content)
    with caplog.at_level("WARNING", logger="hindsight.analysis.engine"):
        engine = Engine(
            EngineSettings(
                stockfish="/nonexistent/stockfish", depth=8, threads=1, cache=cache
            )
        )
    assert "engine cache" in caplog.text
    engine.close()
    assert json.loads(cache.read_text()) == {}


@needs_stockfish
def test_corrupt_cache_gets_new_entries(tmp_path: Path) -> None:
    cache = tmp_path / "engine.json"
    cache.write_text("{not json")
    with Engine(
        EngineSettings(
            stockfish=STOCKFISH or "stockfish", depth=8, threads=1, cache=cache
        )
    ) as engine:
        lines = engine.lines(chess.Board(), 1)
    assert len(json.loads(cache.read_text())) == 1
    reused = Engine(
        EngineSettings(
            stockfish="/nonexistent/stockfish", depth=8, threads=1, cache=cache
        )
    )
    assert reused.lines(chess.Board(), 1) == lines


@needs_stockfish
def test_mate_line(tmp_path: Path) -> None:
    board = chess.Board("6k1/5ppp/8/8/8/8/8/R5K1 w - - 0 1")
    with Engine(
        EngineSettings(
            stockfish=STOCKFISH or "stockfish",
            depth=8,
            threads=1,
            cache=tmp_path / "c.json",
        )
    ) as engine:
        line = engine.lines(board, 1)[0]
        assert line.mate == 1
        assert line.san[0] == "Ra8#"
        assert engine.lines(chess.Board("R5k1/5ppp/8/8/8/8/8/6K1 b - - 1 1"), 1) == []


@needs_stockfish
def test_judge(tmp_path: Path) -> None:
    board = chess.Board("6k1/5ppp/8/8/8/8/8/R5K1 w - - 0 1")
    with Engine(
        EngineSettings(
            stockfish=STOCKFISH or "stockfish",
            depth=8,
            threads=1,
            cache=tmp_path / "c.json",
        )
    ) as engine:
        best = engine.judge(board, San("Ra8#"))
        assert (best.best, best.drop) == ("Ra8#", 0)

        blunder = engine.judge(board, San("Kf1"))
        assert blunder.best == "Ra8#"
        assert blunder.drop > 0
        black = chess.Board("4k3/8/8/3q4/8/8/3R4/4K3 b - - 0 1")
        hang = engine.judge(black, San("Qd4"))
        assert hang.drop > 30


@needs_stockfish
def test_judge_rejects_moves_that_are_not_legal(tmp_path: Path) -> None:
    board = chess.Board("6k1/5ppp/8/8/8/8/8/R5K1 w - - 0 1")
    with Engine(
        EngineSettings(
            stockfish=STOCKFISH or "stockfish",
            depth=8,
            threads=1,
            cache=tmp_path / "c.json",
        )
    ) as engine:
        for bad in ("Qd4", "--", "0000", "Rb8", "nonsense"):
            with pytest.raises(
                ValueError, match=r"illegal|invalid|ambiguous|not legal"
            ):
                engine.judge(board, San(bad))


@needs_stockfish
def test_judge_best_is_the_first_of_three_lines(tmp_path: Path) -> None:
    board = chess.Board("6k1/5ppp/8/8/8/8/8/R5K1 w - - 0 1")
    with Engine(
        EngineSettings(
            stockfish=STOCKFISH or "stockfish",
            depth=8,
            threads=1,
            cache=tmp_path / "c.json",
        )
    ) as engine:
        judgement = engine.judge(board, San("Kf1"))
        assert judgement.best == engine.lines(board, 3)[0].san[0]


def test_default_settings() -> None:
    assert EngineSettings() == EngineSettings(
        stockfish="stockfish",
        depth=18,
        threads=2,
        cache=Path("data/explain/engine-cache.json"),
    )
