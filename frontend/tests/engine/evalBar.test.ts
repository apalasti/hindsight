import { describe, expect, it } from "vitest";
import { playerShare } from "@/engine/evalBar";

describe("playerShare", () => {
  it("is 50 for an equal position", () => {
    expect(playerShare({ cp: 0 }, "white")).toBe(50);
    expect(playerShare({ cp: 0 }, "black")).toBe(50);
  });
  it("matches the Lichess curve", () => {
    expect(playerShare({ cp: 100 }, "white")).toBeCloseTo(59.1, 1);
    expect(playerShare({ cp: 300 }, "white")).toBeCloseTo(75.1, 1);
  });
  it("flips for a Black Player", () => {
    expect(playerShare({ cp: 100 }, "black")).toBeCloseTo(40.9, 1);
  });
  it("counts mate as a near-total share", () => {
    expect(playerShare({ mate: 3 }, "white")).toBeGreaterThan(99.9);
    expect(playerShare({ mate: 3 }, "black")).toBeLessThan(0.1);
    expect(playerShare({ mate: -3 }, "black")).toBeGreaterThan(99.9);
  });
});
