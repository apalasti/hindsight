import type { Result, Review } from "@/api/types";
import type { Color } from "@/chess/position";

export function formatTimeControl(stored: string): string {
  const found = /^(\d+)(?:\+(\d+))?$/.exec(stored);
  if (!found) return stored;
  const base = Number(found[1]);
  if (base % 60 !== 0) return stored;
  const minutes = `${base / 60} min`;
  return found[2] === undefined ? minutes : `${minutes}+${found[2]}`;
}

export function outcome(
  result: Result,
  player: Color,
): "you won" | "you lost" | "draw" | null {
  if (result === "1/2-1/2") return "draw";
  if (result === "*") return null;
  const whiteWon = result === "1-0";
  return whiteWon === (player === "white") ? "you won" : "you lost";
}

export type MoveRow = { number: number; white: string; black?: string };

export function moveRows(moves: Review["game"]["moves"]): MoveRow[] {
  const rows: MoveRow[] = [];
  for (let ply = 0; ply < moves.length; ply += 2) {
    const row: MoveRow = { number: ply / 2 + 1, white: moves[ply].san };
    if (ply + 1 < moves.length) row.black = moves[ply + 1].san;
    rows.push(row);
  }
  return rows;
}

export type LineToken = { step: number; san: string; number: string | null };

export function lineTokens(from: number, sans: string[]): LineToken[] {
  return sans.map((san, i) => {
    const step = i + 1;
    const ply = from + step;
    const white = (ply - 1) % 2 === 0;
    const number =
      white || i === 0
        ? `${Math.floor((ply - 1) / 2) + 1}${white ? "." : "..."}`
        : null;
    return { step, san, number };
  });
}
