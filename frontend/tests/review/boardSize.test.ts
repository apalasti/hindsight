import { describe, expect, it } from "vitest";
import { dragBoard, fitBoard, layoutFor, parseSaved } from "@/review/boardSize";

describe("layoutFor", () => {
  it("is limited by width at 1280x800", () => {
    const l = layoutFor(1280, 800);
    expect(l.left).toBe(220);
    expect(l.max).toBe(622);
  });
  it("scales the rails at 1440x900", () => {
    const l = layoutFor(1440, 900);
    expect(l.left).toBeCloseTo(244.8);
    expect(l.max).toBe(714);
  });
  it("is limited by height at 1920x1080", () => {
    expect(layoutFor(1920, 1080)).toEqual({ left: 272, right: 440, max: 1006 });
  });
});

describe("fitBoard", () => {
  it("uses the max without a saved size", () => {
    expect(fitBoard(null, 1440, 900)).toBe(714);
  });
  it("keeps a size that fits", () => {
    expect(fitBoard(500, 1440, 900)).toBe(500);
  });
  it("clamps to the window", () => {
    expect(fitBoard(900, 1440, 900)).toBe(714);
  });
  it("floors at 400", () => {
    expect(fitBoard(300, 1440, 900)).toBe(400);
    expect(fitBoard(null, 600, 400)).toBe(400);
  });
});

describe("dragBoard", () => {
  it("follows the larger signed delta", () => {
    expect(dragBoard(600, 30, -10, 1440, 900)).toBe(630);
    expect(dragBoard(600, -50, -80, 1440, 900)).toBe(550);
  });
  it("stops at both ends", () => {
    expect(dragBoard(600, 500, 500, 1440, 900)).toBe(714);
    expect(dragBoard(600, -500, -500, 1440, 900)).toBe(400);
  });
});

describe("parseSaved", () => {
  it("rejects bad values", () => {
    for (const raw of [null, "", "abc", "0", "-5"]) {
      expect(parseSaved(raw)).toBeNull();
    }
  });
  it("reads a number", () => {
    expect(parseSaved("612")).toBe(612);
  });
});
