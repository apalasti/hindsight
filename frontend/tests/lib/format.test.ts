import { describe, expect, it } from "vitest";
import { formatTimeControl, lineTokens, moveRows, outcome } from "@/lib/format";

describe("formatTimeControl", () => {
  it.each([
    ["900+10", "15 min+10"],
    ["600", "10 min"],
    ["180+2", "3 min+2"],
    ["1/86400", "1/86400"],
    ["-", "-"],
    ["90", "90"],
  ])("%s -> %s", (stored, shown) => {
    expect(formatTimeControl(stored)).toBe(shown);
  });
});

describe("outcome", () => {
  it.each([
    ["1-0", "white", "you won"],
    ["1-0", "black", "you lost"],
    ["0-1", "black", "you won"],
    ["0-1", "white", "you lost"],
    ["1/2-1/2", "white", "draw"],
    ["*", "black", null],
  ] as const)("%s as %s -> %s", (result, player, expected) => {
    expect(outcome(result, player)).toBe(expected);
  });
});

describe("moveRows", () => {
  const move = (san: string) => ({ san, clock: null });

  it("pairs plies into numbered rows, starting at 1", () => {
    expect(
      moveRows([move("e4"), move("e5"), move("Nf3"), move("Nc6")]),
    ).toEqual([
      { number: 1, white: "e4", black: "e5" },
      { number: 2, white: "Nf3", black: "Nc6" },
    ]);
  });

  it("leaves black out of the last row after an odd number of plies", () => {
    const rows = moveRows([move("e4"), move("e5"), move("Nf3")]);
    expect(rows).toEqual([
      { number: 1, white: "e4", black: "e5" },
      { number: 2, white: "Nf3" },
    ]);
    expect("black" in rows[1]).toBe(false);
  });
});

describe("lineTokens", () => {
  it("opens with Black's number and an ellipsis", () => {
    expect(lineTokens(13, ["b5", "Bb3", "d6"])).toEqual([
      { step: 1, san: "b5", number: "7..." },
      { step: 2, san: "Bb3", number: "8." },
      { step: 3, san: "d6", number: null },
    ]);
  });

  it("numbers a line from the start position", () => {
    expect(lineTokens(0, ["d4", "d5", "c4"])).toEqual([
      { step: 1, san: "d4", number: "1." },
      { step: 2, san: "d5", number: null },
      { step: 3, san: "c4", number: "2." },
    ]);
  });

  it("numbers a line after Black's move", () => {
    expect(lineTokens(2, ["Nf3"])).toEqual([
      { step: 1, san: "Nf3", number: "2." },
    ]);
  });
});
