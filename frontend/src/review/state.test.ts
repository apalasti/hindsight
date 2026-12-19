import { describe, expect, it } from "vitest";
import { playFrom } from "./positions";
import {
  currentGamePly,
  currentPosition,
  initReview,
  reviewReducer,
} from "./state";

const START = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1";
const sans = ["e4", "e5", "Nf3", "Nc6", "Bb5"];

const fresh = (player: "white" | "black" = "white") =>
  initReview({ sans, player });

describe("initReview", () => {
  it.each(["white", "black"] as const)(
    "starts at the start, %s at the bottom",
    (player) => {
      const state = fresh(player);
      expect(state.orientation).toBe(player);
      expect(state.cursor).toEqual({ ply: 0, step: 0 });
      expect(currentPosition(state).fen).toBe(START);
      expect(currentPosition(state).lastMove).toBeNull();
      expect(currentGamePly(state)).toBeNull();
    },
  );
});

describe("nav", () => {
  it("forward and back move one ply", () => {
    const one = reviewReducer(fresh(), { type: "nav", to: "forward" });
    expect(one.cursor.ply).toBe(1);
    const two = reviewReducer(one, { type: "nav", to: "forward" });
    expect(two.cursor.ply).toBe(2);
    expect(reviewReducer(two, { type: "nav", to: "back" }).cursor.ply).toBe(1);
  });

  it("returns the same state when nothing moves", () => {
    const state = fresh();
    expect(reviewReducer(state, { type: "nav", to: "back" })).toBe(state);
    expect(reviewReducer(state, { type: "nav", to: "start" })).toBe(state);
    const end = reviewReducer(state, { type: "nav", to: "end" });
    expect(end.cursor.ply).toBe(5);
    expect(reviewReducer(end, { type: "nav", to: "forward" })).toBe(end);
    expect(reviewReducer(end, { type: "nav", to: "end" })).toBe(end);
  });

  it("start goes to ply 0", () => {
    const end = reviewReducer(fresh(), { type: "nav", to: "end" });
    expect(reviewReducer(end, { type: "nav", to: "start" }).cursor.ply).toBe(0);
  });
});

describe("select", () => {
  it("puts the board after the clicked move", () => {
    const state = reviewReducer(fresh(), { type: "select", ply: 1 });
    expect(state.cursor).toEqual({ ply: 1, step: 0 });
    expect(currentGamePly(state)).toBe(1);
    expect(currentPosition(state).lastMove).toEqual(["e2", "e4"]);
    expect(currentPosition(state).san).toBe("e4");
    expect(currentPosition(state).turn).toBe("black");
  });
});

describe("check", () => {
  it("is set after a checking move", () => {
    const mate = ["e4", "e5", "Bc4", "Nc6", "Qh5", "Nf6", "Qxf7#"];
    const state = reviewReducer(initReview({ sans: mate, player: "white" }), {
      type: "nav",
      to: "end",
    });
    expect(currentPosition(state).check).toBe(true);
    expect(currentPosition(state).lastMove).toEqual(["h5", "f7"]);
    const before = reviewReducer(state, { type: "nav", to: "back" });
    expect(currentPosition(before).check).toBe(false);
  });
});

describe("flip", () => {
  it("toggles orientation and keeps the cursor", () => {
    const at = reviewReducer(fresh(), { type: "select", ply: 3 });
    const flipped = reviewReducer(at, { type: "flip" });
    expect(flipped.orientation).toBe("black");
    expect(flipped.cursor).toEqual(at.cursor);
    expect(reviewReducer(flipped, { type: "flip" }).orientation).toBe("white");
  });
});

describe("playFrom", () => {
  it("throws on an illegal SAN", () => {
    expect(() => playFrom(START, ["e4", "e4"])).toThrow();
  });
});
