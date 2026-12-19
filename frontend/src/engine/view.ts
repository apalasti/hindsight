import type { Key } from "@lichess-org/chessground/types";
import type { Analysis, EngineLine } from "./session";
import { ghostMove, type Score } from "./uci";

export type Best = { from: Key; to: Key; score: Score };
export type EngineView = {
  lines: EngineLine[];
  depth: number | null;
  score: Score | null;
  best: Best | null;
  fresh: boolean;
};

export function viewFor(analysis: Analysis | null, fen: string): EngineView {
  if (!analysis)
    return { lines: [], depth: null, score: null, best: null, fresh: false };
  const fresh = analysis.fen === fen;
  const first = analysis.lines[0];
  return {
    lines: analysis.lines,
    depth: analysis.depth,
    score: first?.score ?? null,
    best:
      fresh && first?.uci[0]
        ? { ...ghostMove(first.uci), score: first.score }
        : null,
    fresh,
  };
}
