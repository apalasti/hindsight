import { describe, expect, it } from "vitest";
import type { Explanation, Review } from "@/api/types";
import { clockLine, moveLabel, withExplanation } from "@/review/explanation";

const game = (
  player: "white" | "black",
  clocks: (number | null)[],
  timeControl = "900+10",
) =>
  ({
    player,
    timeControl,
    moves: clocks.map((clock, i) => ({ san: `m${i}`, clock })),
  }) as Review["game"];

describe("moveLabel", () => {
  it.each([
    [0, "e4", "1.e4"],
    [1, "e5", "1...e5"],
    [20, "Nge2", "11.Nge2"],
    [21, "Qc7", "11...Qc7"],
  ])("ply %i -> %s", (ply, san, label) => {
    expect(moveLabel(ply, san)).toBe(label);
  });
});

describe("clockLine", () => {
  it("shows each side's clock after its last move before the position", () => {
    const g = game("black", [909.1, 902.3, 955.0, 901.8, 969.2, 907.6]);
    expect(clockLine(g, 5)).toBe("You 15:01 · White 16:09");
    expect(clockLine(g, 4)).toBe("You 15:01 · White 15:55");
  });

  it("shows the Player as You on either side", () => {
    const g = game("white", [909.1, 902.3, 955.0, 901.8]);
    expect(clockLine(g, 4)).toBe("You 15:55 · Black 15:01");
  });

  it("falls back to the base time for a side that has not moved", () => {
    const g = game("black", [909.1, 902.3]);
    expect(clockLine(g, 0)).toBe("You 15:00 · White 15:00");
    expect(clockLine(g, 1)).toBe("You 15:00 · White 15:09");
    expect(clockLine(game("white", [], "600+0"), 0)).toBe(
      "You 10:00 · Black 10:00",
    );
  });

  it("drops the tenths without rounding up, and shows hours", () => {
    expect(clockLine(game("white", [59.99, 3725.9]), 2)).toBe(
      "You 0:59 · Black 1:02:05",
    );
  });
});

describe("withExplanation", () => {
  const e = (ply: number, move = `m${ply}`) => ({ ply, move }) as Explanation;
  const review = (...explanations: Explanation[]) =>
    ({ game: { id: "g" }, moments: [], explanations }) as unknown as Review;

  it("inserts in ply order", () => {
    const result = withExplanation(review(e(5), e(20)), e(12));
    expect(result.explanations.map((x) => x.ply)).toEqual([5, 12, 20]);
  });

  it("replaces the Explanation of the same ply", () => {
    const result = withExplanation(review(e(5), e(12, "old")), e(12, "new"));
    expect(result.explanations.map((x) => x.move)).toEqual(["m5", "new"]);
  });
});
