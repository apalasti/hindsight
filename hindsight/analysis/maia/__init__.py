"""Maia-3 23M move probabilities, run with onnxruntime from models/maia3-23m.onnx."""

from pathlib import Path

import chess
import numpy as np
import onnxruntime as ort

from hindsight.analysis.game import San

MODEL = Path(__file__).resolve().parents[3] / "models" / "maia3-23m.onnx"
HISTORY = 8
PROMOTIONS = "qrbn"


def _tokens(board: chess.Board) -> np.ndarray:
    """(64, 12) piece planes, mirrored when Black is to move so the mover is always White."""
    if board.turn == chess.BLACK:
        board = board.mirror()
    planes = np.zeros((64, 12), dtype=np.float32)
    for square, piece in board.piece_map().items():
        planes[
            square, piece.piece_type - 1 + (6 if piece.color == chess.BLACK else 0)
        ] = 1
    return planes


def encode(board: chess.Board) -> np.ndarray:
    """(64, 96) input: the last 8 positions, oldest first, short histories padded with the first one."""
    replay = board.root()
    history = [_tokens(replay)]
    for move in board.move_stack:
        replay.push(move)
        history.append(_tokens(replay))
    history = history[-HISTORY:]
    history = [history[0]] * (HISTORY - len(history)) + history
    return np.concatenate(history, axis=1)


def _index(move: chess.Move, turn: chess.Color) -> int:
    """Logit index: from*64+to for 4096 moves, then 256 promotions by (from file, to file, piece)."""
    if turn == chess.BLACK:
        move = chess.Move(
            chess.square_mirror(move.from_square),
            chess.square_mirror(move.to_square),
            move.promotion,
        )
    if move.promotion:
        files = chess.square_file(move.from_square) * 8 + chess.square_file(
            move.to_square
        )
        return 4096 + files * 4 + PROMOTIONS.index(chess.piece_symbol(move.promotion))
    return move.from_square * 64 + move.to_square


class Maia:
    """Loads the model once; probabilities() gives each legal move's chance for the side to move."""

    def __init__(self, model: Path = MODEL) -> None:
        self._session = ort.InferenceSession(
            str(model), providers=["CPUExecutionProvider"]
        )
        self._cache: dict[tuple, dict[San, float]] = {}

    def probabilities(
        self, board: chess.Board, self_elo: int, oppo_elo: int
    ) -> dict[San, float]:
        """SAN -> probability for the side to move, most likely first; self_elo is the mover's rating.

        The board must carry its move stack: the model reads the last 8 positions.
        A board built from a FEN has none, and Maia then pads the history with copies of that one position and gives wrong probabilities.
        """
        key = (board.root().fen(), tuple(board.move_stack), self_elo, oppo_elo)
        if key not in self._cache:
            self._cache[key] = self._run(board, self_elo, oppo_elo)
        return dict(self._cache[key])

    def _run(
        self, board: chess.Board, self_elo: int, oppo_elo: int
    ) -> dict[San, float]:
        feed = {
            "tokens": encode(board)[None],
            "self_elo": np.array([self_elo], dtype=np.int64),
            "oppo_elo": np.array([oppo_elo], dtype=np.int64),
        }
        logits = self._session.run(None, feed)[0][0]
        moves = list(board.legal_moves)
        z = np.array([logits[_index(m, board.turn)] for m in moves], dtype=np.float64)
        z = np.exp(z - z.max())
        z /= z.sum()
        ranked = sorted(zip(moves, z, strict=True), key=lambda pair: -pair[1])
        return {San(board.san(m)): float(p) for m, p in ranked}
