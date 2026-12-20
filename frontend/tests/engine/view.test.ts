import { describe, expect, it } from "vitest";
import type { Analysis } from "@/engine/session";
import { viewFor } from "@/engine/view";

const FEN = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1";
const analysis: Analysis = {
  fen: FEN,
  depth: 14,
  lines: [
    { score: { cp: 30 }, sans: ["e4", "e5"], uci: ["e2e4", "e7e5"] },
    { score: { cp: 20 }, sans: ["d4"], uci: ["d2d4"] },
  ],
};

const OTHER = "8/8/8/8/8/8/8/K6k w - - 0 1";

describe("viewFor", () => {
  it("is fresh with lines, depth, score and best move for the board's position", () => {
    expect(viewFor(analysis, FEN)).toEqual({
      lines: analysis.lines,
      depth: 14,
      score: { cp: 30 },
      best: { from: "e2", to: "e4", score: { cp: 30 } },
      fresh: true,
    });
  });

  it("keeps the old lines, depth and score but drops best for another position", () => {
    expect(viewFor(analysis, OTHER)).toEqual({
      lines: analysis.lines,
      depth: 14,
      score: { cp: 30 },
      best: null,
      fresh: false,
    });
  });

  it("gives nothing without an analysis", () => {
    expect(viewFor(null, FEN)).toEqual({
      lines: [],
      depth: null,
      score: null,
      best: null,
      fresh: false,
    });
  });

  it("has no best move when the first line has no moves", () => {
    const bare: Analysis = {
      ...analysis,
      lines: [{ score: { cp: 0 }, sans: [], uci: [] }],
    };
    expect(viewFor(bare, FEN).best).toBeNull();
  });
});
