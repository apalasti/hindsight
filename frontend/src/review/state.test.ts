import type { Key } from "@lichess-org/chessground/types";
import { describe, expect, it } from "vitest";
import type { Explanation } from "@/api/types";
import type { Color } from "@/chess/position";
import {
  boardMarks,
  feedbackAnchor,
  currentPosition,
  initReview,
  linePressed,
  momentPly,
  moveListView,
  nextMoment,
  ownerOf,
  railView,
  refTarget,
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
    expect(moveListView(at2)).toEqual({
      ply: 2,
      line: null,
      lineStep: null,
      open: null,
    });
    const lined = act(at2, move("d2", "d4"), move("d7", "d5"));
    expect(moveListView(lined)).toEqual({
      ply: null,
      line: { from: 2, sans: ["d4", "d5"] },
      lineStep: 2,
      open: null,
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
  });

  it("shows the owner's Explanation", () => {
    expect(railView(at(22), [explanation])).toEqual({
      kind: "explanation",
      explanation,
    });
    expect(railView(at(25), [explanation])).toEqual({
      kind: "explain",
      ply: 24,
    });
  });

  it("offers the last game move, whichever colour played it", () => {
    expect(railView(at(5), [])).toEqual({ kind: "explain", ply: 4 });
    expect(railView(at(6), [])).toEqual({ kind: "explain", ply: 5 });
  });

  it("offers nothing when an Explanation owns the board", () => {
    const one = [expl(5)];
    expect(railView(at(5), one).kind).toBe("explanation");
    expect(railView(at(6), one).kind).toBe("explanation");
  });

  it("offers nothing inside a line", () => {
    const line = act(at(5), move("a7", "a6"));
    expect(line.line).not.toBeNull();
    expect(railView(line, [])).toEqual({ kind: "empty" });
    expect(railView(act(line, move("a2", "a3")), [])).toEqual({
      kind: "empty",
    });
  });

  it("offers nothing at the end of the game when the last move is explained", () => {
    const last = long.length - 1;
    expect(railView(at(long.length), [expl(last)]).kind).toBe("explanation");
  });

  it("offers the last move after a piece move equal to the game move", () => {
    const state = act(at(4), move("b1", "c3"));
    expect(state.cursor.ply).toBe(5);
    expect(railView(state, [])).toEqual({ kind: "explain", ply: 4 });
  });
});

describe("feedbackAnchor", () => {
  const e21 = expl(21);

  it("is the start with no Explanation at the start", () => {
    expect(feedbackAnchor(at(0), [e21])).toEqual({
      ply: 0,
      explanation: null,
    });
  });

  it("is the game ply and the owner on an explained ply", () => {
    expect(feedbackAnchor(at(22), [e21])).toEqual({
      ply: 22,
      explanation: e21.id,
    });
  });

  it("has no ply inside a line but keeps the owner", () => {
    const state = reviewReducer(at(21), {
      type: "playPath",
      from: 21,
      sans: ["Qc7", "g4"],
    });
    expect(feedbackAnchor(state, [e21])).toEqual({
      ply: null,
      explanation: e21.id,
    });
  });
});

describe("references", () => {
  const e21 = expl(21);
  const play = (state: ReviewState, sans: string[]) =>
    reviewReducer(state, { type: "playPath", from: 21, sans });
  const show = (state: ReviewState, sans: string[]) =>
    reviewReducer(state, { type: "showLine", from: 21, sans });
  const best = ["a5", "Ng3", "a4"];

  it("plays a path made only of game moves by advancing the game", () => {
    const state = play(at(21), ["Qc7"]);
    expect(state.line).toBeNull();
    expect(state.cursor).toEqual({ ply: 22, step: 0 });
    expect(ownerOf(state, [e21])).toBe(e21);
  });

  it("advances the game over the leading game moves, then opens a line", () => {
    const state = play(at(21), ["Qc7", "g4"]);
    expect(state.line?.from).toBe(22);
    expect(state.line?.sans).toEqual(["g4"]);
    expect(state.cursor).toEqual({ ply: 22, step: 1 });
    expect(ownerOf(state, [e21])).toBe(e21);
  });

  it("opens a line from the Explanation's position when the first move leaves the game", () => {
    const state = play(at(21), best);
    expect(state.line?.from).toBe(21);
    expect(state.cursor).toEqual({ ply: 21, step: 3 });
    expect(currentPosition(state).san).toBe("a4");
    expect(currentPosition(state).lastMove).toEqual(["a5", "a4"]);
    expect(railView(state, [e21])).toEqual({
      kind: "explanation",
      explanation: e21,
    });
  });

  it("plays a path from the Explanation's position wherever the board is", () => {
    const state = play(at(30), ["Qc7"]);
    expect(state.line).toBeNull();
    expect(state.cursor.ply).toBe(22);
  });

  it("resolves a game move to the path of game moves up to it", () => {
    const target = refTarget(at(21), e21, { kind: "game", ply: 5 });
    expect(target?.from).toBe(0);
    expect(target?.sans).toEqual(long.slice(0, 6));
    expect(target?.arrow).toEqual(["f8", "c5"]);
    const state = reviewReducer(at(21), {
      type: "playPath",
      from: target!.from,
      sans: target!.sans,
    });
    expect(state.line).toBeNull();
    expect(state.cursor.ply).toBe(6);
    expect(ownerOf(state, [e21])).toBe(e21);
  });

  it("resolves a path to the arrow of its last move", () => {
    expect(
      refTarget(at(21), e21, { kind: "path", sans: ["Qc7", "g4"] })?.arrow,
    ).toEqual(["g2", "g4"]);
  });

  it("gives nothing for a game move outside the game", () => {
    expect(refTarget(at(21), e21, { kind: "game", ply: 32 })).toBeNull();
    expect(refTarget(at(21), e21, { kind: "game", ply: 31 })).not.toBeNull();
  });

  it("leaves the state alone for an illegal path", () => {
    const state = at(21);
    expect(play(state, ["Qc7", "Qh1"])).toBe(state);
    expect(refTarget(state, e21, { kind: "path", sans: ["g4"] })).toBeNull();
  });

  it("shows a line at its first move, and it stays pressed while the Player walks it", () => {
    let state = show(at(30), best);
    expect(state.cursor).toEqual({ ply: 21, step: 1 });
    for (const step of [1, 2, 3, 0])
      expect(
        linePressed(
          reviewReducer(state, { type: "selectLine", step }),
          21,
          best,
        ),
      ).toBe(true);
    state = reviewReducer(state, { type: "nav", to: "end" });
    expect(linePressed(state, 21, best)).toBe(true);
    expect(linePressed(state, 21, ["a5", "Ng3"])).toBe(false);
    expect(linePressed(state, 22, best)).toBe(false);
    expect(linePressed(at(21), 21, best)).toBe(false);
  });

  it("keeps the Explanation when a line is shown", () => {
    expect(ownerOf(show(at(21), best), [e21])).toBe(e21);
  });

  it("shows a line that repeats the game as a line", () => {
    const state = show(at(21), ["Qc7", "Ng3"]);
    expect(state.line?.sans).toEqual(["Qc7", "Ng3"]);
    expect(state.cursor).toEqual({ ply: 21, step: 1 });
  });

  it("brings a pressed line back to its first move on a second click", () => {
    const once = show(at(21), best);
    const later = reviewReducer(once, { type: "nav", to: "end" });
    expect(show(later, best)).toEqual(once);
    expect(linePressed(show(later, best), 21, best)).toBe(true);
  });

  it("releases the badge when a piece move cuts the line, or another badge replaces it", () => {
    const state = show(at(21), best);
    const cut = act(state, move("g2", "g4"));
    expect(linePressed(cut, 21, best)).toBe(false);
    const other = show(state, ["Qc7", "g4"]);
    expect(linePressed(other, 21, best)).toBe(false);
    expect(linePressed(other, 21, ["Qc7", "g4"])).toBe(true);
  });

  it("leaves the state alone for an illegal line", () => {
    const state = at(21);
    expect(show(state, ["g4"])).toBe(state);
  });
});

describe("boardMarks with a hover", () => {
  it("draws an orange arrow for a move and a square fill for a square", () => {
    expect(
      boardMarks(fresh(), null, { kind: "move", from: "a7", to: "a5" }).arrows,
    ).toEqual([{ from: "a7", to: "a5", kind: "ref" }]);
    expect(boardMarks(fresh(), null, { kind: "square", square: "d8" })).toEqual(
      { arrows: [], squares: [{ square: "d8", kind: "hover" }] },
    );
  });
});

describe("moments", () => {
  const explained = [12, 13].map(expl);
  const owner = (state: ReviewState) => ownerOf(state, explained)?.ply ?? null;
  const open = (ply: number): Action => ({ type: "openMoment", ply });
  const moments = [
    { ply: 13, kind: "miss" as const },
    { ply: 20, kind: "blunder" as const },
  ];

  it("opens the Moment's own Explanation although the one before exists", () => {
    expect(owner(at(13))).toBe(12);
    const state = act(at(2), open(13));
    expect(state.cursor).toEqual({ ply: 13, step: 0 });
    expect(state.line).toBeNull();
    expect(owner(state)).toBe(13);
  });

  it("drops a line", () => {
    const lined = act(at(13), { type: "playLine", sans: ["a6"] });
    expect(lined.line).not.toBeNull();
    const state = act(lined, open(13));
    expect(state.line).toBeNull();
    expect(owner(state)).toBe(13);
  });

  it("keeps the owner while going forward, exploring a line and coming back", () => {
    const state = act(at(2), open(13));
    expect(owner(act(state, nav("forward")))).toBe(13);
    const lined = act(state, { type: "playLine", sans: ["a6"] });
    expect(owner(lined)).toBe(13);
    expect(owner(act(lined, nav("back"), nav("back")))).toBe(13);
  });

  it("ends when the board goes to another game ply", () => {
    const state = act(at(2), open(13));
    expect(owner(act(state, nav("back")))).toBe(12);
    expect(owner(act(state, { type: "select", ply: 30 }))).toBeNull();
  });

  it("is opened at load by initReview", () => {
    const loaded = initReview({
      sans: long,
      player: "black",
      open: momentPly(moments, 1),
    });
    expect(loaded).toEqual(
      act(initReview({ sans: long, player: "black" }), open(20)),
    );
    const none = initReview({
      sans: long,
      player: "black",
      open: momentPly(moments, 9),
    });
    expect(momentPly(moments, 9)).toBeUndefined();
    expect(none.cursor.ply).toBe(0);
    expect(owner(none)).toBeNull();
  });

  it("finds the next Moment by ply", () => {
    expect(nextMoment(moments, 5)).toBe(moments[0]);
    expect(nextMoment(moments, 13)).toBe(moments[1]);
    expect(nextMoment(moments, 20)).toBeNull();
  });

  it("shades the cell after the owner's ply", () => {
    const state = act(at(2), open(13));
    expect(moveListView(state, ownerOf(state, explained)).open).toBe(14);
    expect(moveListView(at(2), null).open).toBeNull();
  });
});
