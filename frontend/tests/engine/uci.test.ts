import { describe, expect, it } from "vitest";
import {
  formatScore,
  ghostMove,
  parseInfo,
  pillSide,
  pvToSans,
  whiteScore,
} from "@/engine/uci";

describe("parseInfo", () => {
  it("reads depth, multipv, cp score and pv", () => {
    expect(
      parseInfo(
        "info depth 12 seldepth 18 multipv 2 score cp -34 nodes 1000 nps 5000 time 20 pv e7e5 g1f3 b8c6",
      ),
    ).toEqual({
      multipv: 2,
      depth: 12,
      score: { cp: -34 },
      pv: ["e7e5", "g1f3", "b8c6"],
    });
  });

  it("reads a mate score and defaults multipv to 1", () => {
    expect(parseInfo("info depth 5 score mate -3 pv h4h2")).toEqual({
      multipv: 1,
      depth: 5,
      score: { mate: -3 },
      pv: ["h4h2"],
    });
  });

  it.each([
    "bestmove e2e4 ponder e7e5",
    "info depth 3 currmove e2e4 currmovenumber 1",
    "info string NNUE evaluation using nn-1234.nnue",
    "info depth 8 multipv 1 score cp 10 lowerbound pv e2e4",
    "info depth 8 multipv 1 score cp 10 upperbound pv e2e4",
    "info depth 8 multipv 1 nodes 5",
  ])("ignores %s", (line) => {
    expect(parseInfo(line)).toBeNull();
  });
});

describe("whiteScore", () => {
  it("negates when Black is to move", () => {
    expect(whiteScore({ cp: 40 }, "black")).toEqual({ cp: -40 });
    expect(whiteScore({ mate: 3 }, "black")).toEqual({ mate: -3 });
  });
  it("keeps it when White is to move", () => {
    expect(whiteScore({ cp: 40 }, "white")).toEqual({ cp: 40 });
  });
});

describe("formatScore", () => {
  it.each([
    [{ cp: 40 }, "+0.4"],
    [{ cp: -260 }, "-2.6"],
    [{ cp: 0 }, "0.0"],
    [{ cp: -4 }, "0.0"],
    [{ cp: 4 }, "0.0"],
    [{ cp: 1234 }, "+12.3"],
    [{ mate: 3 }, "M3"],
    [{ mate: -3 }, "-M3"],
  ])("%j -> %s", (score, text) => {
    expect(formatScore(score)).toBe(text);
  });
});

describe("pvToSans", () => {
  const start = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1";
  it("plays UCI moves into SAN", () => {
    expect(pvToSans(start, ["e2e4", "e7e5", "g1f3"])).toEqual([
      "e4",
      "e5",
      "Nf3",
    ]);
  });
  it("stops at the first illegal move", () => {
    expect(pvToSans(start, ["e2e4", "e2e4", "g1f3"])).toEqual(["e4"]);
  });
  it("caps the length", () => {
    expect(pvToSans(start, ["e2e4", "e7e5", "g1f3"], 2)).toEqual(["e4", "e5"]);
  });
  it("handles promotion", () => {
    expect(pvToSans("8/P6k/8/8/8/8/8/K7 w - - 0 1", ["a7a8q"])).toEqual([
      "a8=Q",
    ]);
  });
});

describe("ghostMove", () => {
  it("takes from and to of the first move", () => {
    expect(ghostMove(["g1f3", "b8c6"])).toEqual({ from: "g1", to: "f3" });
    expect(ghostMove(["a7a8q"])).toEqual({ from: "a7", to: "a8" });
  });
});

describe("pillSide", () => {
  it("follows the displayed text", () => {
    expect(formatScore({ cp: -3 })).toBe("0.0");
    expect(pillSide({ cp: -3 })).toBe("white");
    expect(pillSide({ cp: 0 })).toBe("white");
    expect(pillSide({ cp: -40 })).toBe("black");
    expect(pillSide({ mate: 3 })).toBe("white");
    expect(pillSide({ mate: -3 })).toBe("black");
  });
});
