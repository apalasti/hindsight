import type { Key } from "@lichess-org/chessground/types";
import { Chess } from "chess.js";

export type Color = "white" | "black";

export type Position = {
  fen: string;
  san: string | null;
  lastMove: [Key, Key] | null;
  check: boolean;
  turn: Color;
};

export const START_FEN =
  "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1";

export const turnOf = (fen: string): Color =>
  fen.split(" ")[1] === "b" ? "black" : "white";

export function playFrom(fen: string, sans: string[]): Position[] {
  const chess = new Chess(fen);
  const positions: Position[] = [
    {
      fen,
      san: null,
      lastMove: null,
      check: chess.inCheck(),
      turn: turnOf(fen),
    },
  ];
  for (const san of sans) {
    const move = chess.move(san);
    const next = chess.fen();
    positions.push({
      fen: next,
      san: move.san,
      lastMove: [move.from, move.to],
      check: chess.inCheck(),
      turn: turnOf(next),
    });
  }
  return positions;
}

export function tryPlayFrom(fen: string, sans: string[]): Position[] | null {
  try {
    return playFrom(fen, sans);
  } catch {
    return null;
  }
}

export const gamePositions = (sans: string[]) => playFrom(START_FEN, sans);

export function legalDests(fen: string): Map<Key, Key[]> {
  const dests = new Map<Key, Key[]>();
  for (const move of new Chess(fen).moves({ verbose: true })) {
    const list = dests.get(move.from);
    if (list) list.push(move.to);
    else dests.set(move.from, [move.to]);
  }
  return dests;
}

export function sanOf(fen: string, from: Key, to: Key): string | null {
  try {
    return new Chess(fen).move({ from, to, promotion: "q" }).san;
  } catch {
    return null;
  }
}
