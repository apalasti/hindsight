import json
import shutil
from pathlib import Path

import chess
import pytest

from hindsight.explain.engine import Engine, Line, score_text, win_chance

STOCKFISH = shutil.which("stockfish")
needs_stockfish = pytest.mark.skipif(STOCKFISH is None, reason="stockfish missing")


def test_win_chance() -> None:
    assert win_chance(0) == pytest.approx(50)
    assert win_chance(1000) == win_chance(5000)
    assert win_chance(-1000) == win_chance(-5000)
    assert win_chance(1000) == pytest.approx(97.55, abs=0.01)
    assert win_chance(100) + win_chance(-100) == pytest.approx(100)


def test_score_text() -> None:
    assert score_text(Line(35, None, [], [])) == "+0.35"
    assert score_text(Line(-120, None, [], [])) == "-1.20"
    assert score_text(Line(None, 3, [], [])) == "#3"
    assert score_text(Line(None, -2, [], [])) == "-#2"


@needs_stockfish
def test_lines_and_cache(tmp_path: Path) -> None:
    cache = tmp_path / "sub" / "engine.json"
    board = chess.Board()
    with Engine(STOCKFISH, 8, 1, str(cache)) as engine:
        lines = engine.lines(board, 3)
    assert len(lines) == 3
    assert all(
        ln.cp is not None and ln.uci and len(ln.uci) == len(ln.san) for ln in lines
    )
    assert board.san(chess.Move.from_uci(lines[0].uci[0])) == lines[0].san[0]
    assert cache.exists()
    assert any(key.endswith("|8|3") for key in json.loads(cache.read_text()))

    reused = Engine("/nonexistent/stockfish", 8, 1, str(cache))
    assert reused.lines(board, 3) == lines
    reused.close()


@pytest.mark.parametrize("content", [b"{not json", b"[1, 2]", b"\xff\xfe"])
def test_corrupt_cache_is_empty_and_overwritten(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, content: bytes
) -> None:
    cache = tmp_path / "engine.json"
    cache.write_bytes(content)
    with caplog.at_level("WARNING", logger="hindsight.explain"):
        engine = Engine("/nonexistent/stockfish", 8, 1, str(cache))
    assert "engine cache" in caplog.text
    engine.close()
    assert json.loads(cache.read_text()) == {}


@needs_stockfish
def test_corrupt_cache_gets_new_entries(tmp_path: Path) -> None:
    cache = tmp_path / "engine.json"
    cache.write_text("{not json")
    with Engine(STOCKFISH, 8, 1, str(cache)) as engine:
        lines = engine.lines(chess.Board(), 1)
    assert len(json.loads(cache.read_text())) == 1
    assert (
        Engine("/nonexistent/stockfish", 8, 1, str(cache)).lines(chess.Board(), 1)
        == lines
    )


@needs_stockfish
def test_mate_line(tmp_path: Path) -> None:
    board = chess.Board("6k1/5ppp/8/8/8/8/8/R5K1 w - - 0 1")
    with Engine(STOCKFISH, 8, 1, str(tmp_path / "c.json")) as engine:
        line = engine.lines(board, 1)[0]
        assert line.mate == 1
        assert line.san[0] == "Ra8#"
        assert engine.lines(chess.Board("R5k1/5ppp/8/8/8/8/8/6K1 b - - 1 1"), 1) == []


@needs_stockfish
def test_judge(tmp_path: Path) -> None:
    board = chess.Board("6k1/5ppp/8/8/8/8/8/R5K1 w - - 0 1")
    with Engine(STOCKFISH, 8, 1, str(tmp_path / "c.json")) as engine:
        best = engine.judge(board, chess.Move.from_uci("a1a8"), 3)
        assert (best.best, best.drop) == ("Ra8#", 0)

        blunder = engine.judge(board, chess.Move.from_uci("g1f1"), 3)
        assert blunder.best == "Ra8#"
        assert blunder.drop > 0
        black = chess.Board("4k3/8/8/3q4/8/8/3R4/4K3 b - - 0 1")
        hang = engine.judge(black, chess.Move.from_uci("d5d4"), 3)
        assert hang.drop > 30
