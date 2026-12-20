import { describe, expect, it } from "vitest";
import { arrowShape, visibleArrows } from "@/board/marks";

describe("arrowShape", () => {
  it("draws a straight arrow from centre to a tip short of the target (white)", () => {
    const { shaft, head } = arrowShape(
      { from: "e2", to: "e4", kind: "ref" },
      "white",
    );
    expect(shaft[0]).toEqual([4.5, 6.5]);
    expect(shaft).toHaveLength(2);
    expect(head).toHaveLength(3);
    const tip = head[0];
    expect(tip[0]).toBeCloseTo(4.5);
    expect(tip[1]).toBeCloseTo(4.5 + 0.08);
  });

  it("mirrors for black at the bottom", () => {
    const { shaft } = arrowShape(
      { from: "e2", to: "e4", kind: "ref" },
      "black",
    );
    expect(shaft[0]).toEqual([3.5, 1.5]);
  });

  it("bends a knight move after the two-square leg", () => {
    const { shaft } = arrowShape(
      { from: "b8", to: "c6", kind: "ghost" },
      "white",
    );
    expect(shaft).toHaveLength(3);
    expect(shaft[0]).toEqual([1.5, 0.5]);
    expect(shaft[1]).toEqual([1.5, 2.5]);
  });
});

describe("visibleArrows", () => {
  it("drops duplicates, drops a ghost under a ref, puts ghosts first", () => {
    const ref = { from: "e2", to: "e4", kind: "ref" } as const;
    const ghost = { from: "e2", to: "e4", kind: "ghost" } as const;
    const other = { from: "d2", to: "d4", kind: "ghost" } as const;
    expect(visibleArrows([ref, ref, ghost, other])).toEqual([other, ref]);
  });
});
