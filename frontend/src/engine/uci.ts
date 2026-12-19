import { Chess } from "chess.js";
import type { Key } from "@lichess-org/chessground/types";
import type { Color } from "@/chess/position";

export type Score = { cp: number } | { mate: number };
export type Info = {
  multipv: number;
  depth: number;
  score: Score;
  pv: string[];
};

export function parseInfo(line: string): Info | null {
  if (!line.startsWith("info ")) return null;
  const t = line.split(/\s+/);
  const at = (key: string) => t.indexOf(key);
  const num = (key: string) => Number(t[at(key) + 1]);
  const s = at("score");
  const p = at("pv");
  if (s < 0 || p < 0 || at("depth") < 0) return null;
  const bound = t[s + 3];
  if (bound === "lowerbound" || bound === "upperbound") return null;
  const kind = t[s + 1];
  const value = Number(t[s + 2]);
  if (kind !== "cp" && kind !== "mate") return null;
  return {
    multipv: at("multipv") >= 0 ? num("multipv") : 1,
    depth: num("depth"),
    score: kind === "cp" ? { cp: value } : { mate: value },
    pv: t.slice(p + 1),
  };
}

export function whiteScore(score: Score, turn: Color): Score {
  if (turn === "white") return score;
  return "cp" in score ? { cp: -score.cp } : { mate: -score.mate };
}

export function formatScore(white: Score): string {
  if ("mate" in white)
    return `${white.mate < 0 ? "-" : ""}M${Math.abs(white.mate)}`;
  const pawns = Math.round(Math.abs(white.cp) / 10) / 10;
  if (pawns === 0) return "0.0";
  return `${white.cp > 0 ? "+" : "-"}${pawns.toFixed(1)}`;
}

export const pillSide = (white: Score): Color =>
  formatScore(white).startsWith("-") ? "black" : "white";

export function pvToSans(fen: string, uci: string[], max = 16): string[] {
  const chess = new Chess(fen);
  const sans: string[] = [];
  for (const move of uci.slice(0, max)) {
    try {
      sans.push(
        chess.move({
          from: move.slice(0, 2),
          to: move.slice(2, 4),
          promotion: move[4],
        }).san,
      );
    } catch {
      break;
    }
  }
  return sans;
}

export function ghostMove(pv: string[]): { from: Key; to: Key } {
  return { from: pv[0].slice(0, 2) as Key, to: pv[0].slice(2, 4) as Key };
}
