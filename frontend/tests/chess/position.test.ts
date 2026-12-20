import { describe, expect, it } from "vitest";
import { legalDests, playFrom, sanOf, START_FEN } from "@/chess/position";

describe("legalDests", () => {
  it("lists the 20 opening moves over 10 squares", () => {
    const dests = legalDests(START_FEN);
    expect(dests.size).toBe(10);
    expect([...dests.values()].flat()).toHaveLength(20);
    expect(dests.get("g1")).toEqual(expect.arrayContaining(["f3", "h3"]));
  });

  it("is empty at mate", () => {
    const mated =
      "rnb1kbnr/pppp1ppp/8/4p3/6Pq/5P2/PPPPP2P/RNBQKBNR w KQkq - 1 3";
    expect(legalDests(mated).size).toBe(0);
  });
});

describe("sanOf", () => {
  it("names a legal move and rejects an illegal one", () => {
    expect(sanOf(START_FEN, "e2", "e4")).toBe("e4");
    expect(sanOf(START_FEN, "e2", "e5")).toBeNull();
  });

  it("queens a pawn on the last rank", () => {
    const fen = "r3k3/1P6/8/8/8/8/8/4K3 w - - 0 1";
    expect(sanOf(fen, "b7", "a8")).toBe("bxa8=Q+");
  });
});

describe("playFrom", () => {
  it("throws on an illegal SAN", () => {
    expect(() => playFrom(START_FEN, ["e4", "e4"])).toThrow();
  });

  it("records the side to move after each move", () => {
    expect(playFrom(START_FEN, ["e4", "e5"]).map((p) => p.turn)).toEqual([
      "white",
      "black",
      "white",
    ]);
  });
});
