import type { Key } from "@lichess-org/chessground/types";
import { Chess } from "chess.js";

export type Position = {
  fen: string;
  san: string | null;
  lastMove: [Key, Key] | null;
  check: boolean;
  turn: "white" | "black";
};

export const START_FEN =
  "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1";

const turnOf = (chess: Chess) => (chess.turn() === "w" ? "white" : "black");

export function playFrom(fen: string, sans: string[]): Position[] {
  const chess = new Chess(fen);
  const positions: Position[] = [
    {
      fen,
      san: null,
      lastMove: null,
      check: chess.inCheck(),
      turn: turnOf(chess),
    },
  ];
  for (const san of sans) {
    const move = chess.move(san);
    positions.push({
      fen: chess.fen(),
      san: move.san,
      lastMove: [move.from, move.to],
      check: chess.inCheck(),
      turn: turnOf(chess),
    });
  }
  return positions;
}

export const gamePositions = (sans: string[]) => playFrom(START_FEN, sans);
