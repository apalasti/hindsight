import type { Key } from "@lichess-org/chessground/types";
import { describe, expect, it } from "vitest";
import type { Explanation } from "@/api/types";
import type { Color } from "@/chess/position";
import {
  boardMarks,
  currentPosition,
  initReview,
  moveListView,
  ownerOf,
  railView,
  reviewReducer,
  type Action,
  type Nav,
  type ReviewState,
} from "./state";

const START = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1";
const sans = ["e4", "e5", "Nf3", "Nc6", "Bb5"];

const fresh = (player: Color = "white") => initReview({ sans, player });

describe("initReview", () => {
  it.each(["white", "black"] as const)(
    "starts at the start, %s at the bottom",
    (player) => {
      const state = fresh(player);
      expect(state.orientation).toBe(player);
      expect(state.cursor).toEqual({ ply: 0, step: 0 });
      expect(currentPosition(state).fen).toBe(START);
      expect(currentPosition(state).lastMove).toBeNull();
      expect(moveListView(state).ply).toBeNull();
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
    expect(moveListView(state).ply).toBe(1);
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

const act = (state: ReviewState, ...actions: Action[]) =>
  actions.reduce(reviewReducer, state);
const move = (from: Key, to: Key): Action => ({ type: "pieceMove", from, to });
const nav = (to: Nav): Action => ({
  type: "nav",
  to,
});

describe("pieceMove", () => {
  it("advances along the game when it equals the game move", () => {
    const state = act(fresh(), move("e2", "e4"));
    expect(state.cursor).toEqual({ ply: 1, step: 0 });
    expect(state.line).toBeNull();
  });

  it("starts a line when it differs from the game move", () => {
    const state = act(fresh(), move("d2", "d4"));
    expect(state.line).toMatchObject({ from: 0, sans: ["d4"] });
    expect(state.cursor).toEqual({ ply: 0, step: 1 });
    expect(moveListView(state).ply).toBeNull();
    expect(moveListView(state).lineStep).toBe(1);
    expect(currentPosition(state).lastMove).toEqual(["d2", "d4"]);
  });

  it("extends the line at its end", () => {
    const state = act(fresh(), move("d2", "d4"), move("d7", "d5"));
    expect(state.line?.sans).toEqual(["d4", "d5"]);
    expect(state.cursor.step).toBe(2);
  });

  it("cuts the tail after the cursor", () => {
    const state = act(
      fresh(),
      move("d2", "d4"),
      move("d7", "d5"),
      nav("back"),
      move("g8", "f6"),
    );
    expect(state.line?.sans).toEqual(["d4", "Nf6"]);
    expect(state.cursor.step).toBe(2);
  });

  it("does not advance inside a line, even on the game's next move", () => {
    const state = act(
      fresh(),
      move("d2", "d4"),
      move("d7", "d5"),
      move("e2", "e4"),
    );
    expect(state.line?.sans).toEqual(["d4", "d5", "e4"]);
    expect(state.cursor).toEqual({ ply: 0, step: 3 });
  });

  it("replaces a line sitting at step 0 when the move equals the game move", () => {
    const state = act(
      fresh(),
      move("d2", "d4"),
      nav("start"),
      move("e2", "e4"),
    );
    expect(state.line?.sans).toEqual(["e4"]);
    expect(state.cursor).toEqual({ ply: 0, step: 1 });
  });

  it("ignores an illegal move", () => {
    const state = fresh();
    expect(reviewReducer(state, move("e2", "e5"))).toBe(state);
  });

  it("queens a pawn reaching the last rank", () => {
    const game = ["a4", "h5", "a5", "h4", "a6", "h3", "axb7", "hxg2"];
    const state = act(
      initReview({ sans: game, player: "white" }),
      nav("end"),
      move("b7", "a8"),
    );
    expect(state.line?.sans).toEqual(["bxa8=Q"]);
    expect(currentPosition(state).fen.split(" ")[0].split("/")[0]).toMatch(
      /^Q/,
    );
  });
});

describe("navigation with a line", () => {
  const lined = () =>
    act(fresh(), move("d2", "d4"), move("d7", "d5"), move("c2", "c4"));

  it("forward stops at the end of the line", () => {
    const state = lined();
    expect(reviewReducer(state, nav("forward"))).toBe(state);
  });

  it("back steps inside the line", () => {
    const state = act(lined(), nav("back"));
    expect(state.cursor).toEqual({ ply: 0, step: 2 });
    expect(state.line?.sans).toHaveLength(3);
    expect(act(state, nav("forward")).cursor.step).toBe(3);
  });

  it("start goes to the line start and keeps the line", () => {
    const state = act(lined(), nav("start"));
    expect(state.cursor).toEqual({ ply: 0, step: 0 });
    expect(state.line).not.toBeNull();
    expect(moveListView(state).lineStep).toBeNull();
    expect(moveListView(state).ply).toBeNull();
    expect(reviewReducer(state, nav("start"))).toBe(state);
  });

  it("back at the line start removes the line", () => {
    const from = act(fresh(), { type: "select", ply: 2 }, move("b1", "c3"));
    const state = act(from, nav("back"), nav("back"));
    expect(state.line).toBeNull();
    expect(state.cursor).toEqual({ ply: 2, step: 0 });
    expect(moveListView(state).ply).toBe(2);
  });

  it("end goes to the last step of the line", () => {
    const state = act(lined(), nav("start"), nav("end"));
    expect(state.cursor).toEqual({ ply: 0, step: 3 });
  });

  it("a game move click removes the line", () => {
    const state = act(lined(), { type: "select", ply: 3 });
    expect(state.line).toBeNull();
    expect(state.cursor).toEqual({ ply: 3, step: 0 });
  });

  it("a line move click puts the board there", () => {
    const state = act(lined(), { type: "selectLine", step: 2 });
    expect(state.cursor).toEqual({ ply: 0, step: 2 });
    expect(currentPosition(state).san).toBe("d5");
    const none = fresh();
    expect(reviewReducer(none, { type: "selectLine", step: 1 })).toBe(none);
  });

  it("flip keeps the line", () => {
    const state = lined();
    const flipped = act(state, { type: "flip" });
    expect(flipped.line).toBe(state.line);
    expect(flipped.cursor).toEqual(state.cursor);
  });
});

describe("playLine", () => {
  it("with no moves changes nothing", () => {
    const inGame = reviewReducer(fresh(), { type: "select", ply: 2 });
    expect(reviewReducer(inGame, { type: "playLine", sans: [] })).toBe(inGame);
    const lined = act(inGame, { type: "playLine", sans: ["d4", "d5"] });
    expect(reviewReducer(lined, { type: "playLine", sans: [] })).toBe(lined);
  });

  it("from the game, the line starts at the board and the board steps in", () => {
    const at2 = reviewReducer(fresh(), { type: "select", ply: 2 });
    const state = reviewReducer(at2, {
      type: "playLine",
      sans: ["Nf3", "Nc6", "Bc4"],
    });
    expect(state.line).toMatchObject({ from: 2, sans: ["Nf3", "Nc6", "Bc4"] });
    expect(state.cursor).toEqual({ ply: 2, step: 1 });
  });

  it("keeps the line even when it repeats the game", () => {
    const at2 = reviewReducer(fresh(), { type: "select", ply: 2 });
    const state = reviewReducer(at2, {
      type: "playLine",
      sans: ["Nf3", "Nc6"],
    });
    expect(state.line?.sans).toEqual(["Nf3", "Nc6"]);
  });

  it("from inside a line, drops the moves after the board", () => {
    const at2 = reviewReducer(fresh(), { type: "select", ply: 2 });
    const lined = reviewReducer(at2, {
      type: "playLine",
      sans: ["d4", "d5", "c4"],
    });
    const second = reviewReducer(lined, { type: "selectLine", step: 2 });
    const state = reviewReducer(second, {
      type: "playLine",
      sans: ["Nf3", "Nf6"],
    });
    expect(state.line).toMatchObject({
      from: 2,
      sans: ["d4", "d5", "Nf3", "Nf6"],
    });
    expect(state.cursor).toEqual({ ply: 2, step: 3 });
    expect(currentPosition(state).san).toBe("Nf3");
  });
});

describe("moveListView", () => {
  it("shows the game ply, or the line and its step", () => {
    const at2 = act(fresh(), { type: "select", ply: 2 });
    expect(moveListView(at2)).toEqual({ ply: 2, line: null, lineStep: null });
    const lined = act(at2, move("d2", "d4"), move("d7", "d5"));
    expect(moveListView(lined)).toEqual({
      ply: null,
      line: { from: 2, sans: ["d4", "d5"] },
      lineStep: 2,
    });
  });
});

describe("boardMarks", () => {
  it("draws the ghost arrow for the best move, and none without one", () => {
    const best = { from: "g1", to: "f3", score: { cp: 30 } } as const;
    expect(boardMarks(fresh(), best)).toEqual({
      arrows: [{ from: "g1", to: "f3", kind: "ghost" }],
      squares: [],
    });
    expect(boardMarks(fresh(), null)).toEqual({ arrows: [], squares: [] });
  });
});

const long = [
  "e4",
  "e5",
  "Bc4",
  "Nf6",
  "Nc3",
  "Bc5",
  "d3",
  "O-O",
  "Bg5",
  "h6",
  "Bh4",
  "c6",
  "Qf3",
  "b5",
  "Bb3",
  "d6",
  "h3",
  "Nbd7",
  "a3",
  "Bb7",
  "Nge2",
  "Qc7",
  "Ng3",
  "d5",
  "Nf5",
  "Nh7",
  "exd5",
  "cxd5",
  "Nxd5",
  "Bxd5",
  "Bxd5",
  "Qa5+",
];

const expl = (ply: number): Explanation => ({
  v: 1,
  id: `g:${ply}:${long[ply]}`,
  game: "g",
  ply,
  move: long[ply],
  side: "player",
  sections: [],
  by: { model: "m", engine: "e", depth: 1 },
});
const at = (ply: number) =>
  reviewReducer(initReview({ sans: long, player: "black" }), {
    type: "select",
    ply,
  });
describe("owner", () => {
  const ownerPly = (state: ReviewState, ...plies: number[]) =>
    ownerOf(state, plies.map(expl))?.ply ?? null;

  it("is the Explanation at the board's position or whose move was just played", () => {
    const owners = [20, 21, 22, 23].map((ply) => ownerPly(at(ply), 21));
    expect(owners).toEqual([null, 21, 21, null]);
  });

  it("lets the earlier Explanation win, whatever the input order", () => {
    expect(ownerPly(at(22), 21, 22)).toBe(21);
    expect(ownerPly(at(22), 22, 21)).toBe(21);
    expect(ownerPly(at(23), 22, 21)).toBe(22);
  });

  it("is kept while the Player explores a line", () => {
    const off = act(at(22), move("d3", "d4"));
    expect(off.line).not.toBeNull();
    expect(ownerPly(off, 21)).toBe(21);
    const wandering = act(off, move("d6", "d5"), nav("back"), nav("forward"));
    expect(ownerPly(wandering, 21)).toBe(21);
    expect(ownerPly(act(off, { type: "selectLine", step: 1 }), 21)).toBe(21);
    expect(ownerPly(act(at(21), { type: "playLine", sans: ["a5"] }), 21)).toBe(
      21,
    );
    expect(ownerPly(act(off, nav("back"), nav("back")), 21)).toBe(21);
  });

  it("is gone when a game move far away is clicked", () => {
    const off = act(at(22), move("d3", "d4"));
    expect(ownerPly(act(off, { type: "select", ply: 30 }), 21)).toBeNull();
  });

  it("is kept when the board is flipped", () => {
    expect(ownerPly(act(at(22), { type: "flip" }), 21)).toBe(21);
  });
});

describe("railView", () => {
  const explanation = expl(21);

  it("shows the start text only at the start with no line", () => {
    expect(railView(at(0), [])).toEqual({ kind: "start" });
    expect(railView(act(at(0), move("d2", "d4")), [])).toEqual({
      kind: "empty",
    });
    expect(railView(at(5), [])).toEqual({ kind: "empty" });
  });

  it("shows the owner's Explanation", () => {
    expect(railView(at(22), [explanation])).toEqual({
      kind: "explanation",
      explanation,
    });
    expect(railView(at(25), [explanation])).toEqual({ kind: "empty" });
  });
});
