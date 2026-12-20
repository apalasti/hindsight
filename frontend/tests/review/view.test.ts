import { describe, expect, it } from "vitest";
import type { Color } from "@/chess/position";
import type { Explanation, Moment } from "@/api/types";
import {
  reviewReducer,
  initReview,
  currentPosition,
  type Action,
  type ReviewState,
} from "@/review/state";
import { act, at, expl, long, move, nav } from "./testkit";
import {
  boardMarks,
  linePressed,
  momentPly,
  nextMoment,
  refTarget,
  reviewView,
} from "@/review/view";

const fresh = (player: Color = "white") =>
  initReview({ sans: ["e4", "e5", "Nf3", "Nc6", "Bb5"], player });

const ownerOf = (state: ReviewState, explanations: Explanation[]) => {
  const { rail } = reviewView(state, explanations, []);
  return rail.kind === "explanation" ? rail.explanation : null;
};
const railView = (state: ReviewState, explanations: Explanation[]) =>
  reviewView(state, explanations, []).rail;
const feedbackAnchor = (state: ReviewState, explanations: Explanation[]) =>
  reviewView(state, explanations, []).anchor;
const moveListView = (
  state: ReviewState,
  explanations: Explanation[] = [],
  moments: Moment[] = [],
) => reviewView(state, explanations, moments).moveList;
const pressed = (state: ReviewState, from: number, sans: string[]) =>
  linePressed(
    state.line && { from: state.line.from, sans: state.line.sans },
    from,
    sans,
  );

describe("moveListView", () => {
  it("shows the game ply, or the line and its step", () => {
    const at2 = act(fresh(), { type: "select", ply: 2 });
    expect(moveListView(at2)).toEqual({
      ply: 2,
      line: null,
      lineStep: null,
      open: null,
      momentAt: new Map(),
    });
    const lined = act(at2, move("d2", "d4"), move("d7", "d5"));
    expect(moveListView(lined)).toEqual({
      ply: null,
      line: { from: 2, sans: ["d4", "d5"] },
      lineStep: 2,
      open: null,
      momentAt: new Map(),
    });
  });
});

describe("boardMarks", () => {
  it("draws the ghost arrow for the best move, and none without one", () => {
    const best = { from: "g1", to: "f3", score: { cp: 30 } } as const;
    expect(boardMarks(best, null)).toEqual({
      arrows: [{ from: "g1", to: "f3", kind: "ghost" }],
      squares: [],
    });
    expect(boardMarks(null, null)).toEqual({ arrows: [], squares: [] });
  });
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
      moment: null,
      next: null,
      line: null,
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
      moment: null,
      next: null,
      line: { from: 21, sans: best },
    });
  });

  it("plays a path from the Explanation's position wherever the board is", () => {
    const state = play(at(30), ["Qc7"]);
    expect(state.line).toBeNull();
    expect(state.cursor.ply).toBe(22);
  });

  it("resolves a game move to the path of game moves up to it", () => {
    const target = refTarget(at(21).game, e21, { kind: "game", ply: 5 });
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

  it("closes the Explanation when the move list is clicked on the ply a game path reached", () => {
    const reached = play(at(21), ["Qc7"]);
    const far = reviewReducer(at(21), {
      type: "playPath",
      from: 0,
      sans: long.slice(0, 6),
    });
    expect(far.cursor).toEqual({ ply: 6, step: 0 });
    expect(ownerOf(far, [e21])).toBe(e21);
    expect(ownerOf(act(far, { type: "select", ply: 6 }), [e21])).toBeNull();
    expect(ownerOf(act(reached, { type: "select", ply: 22 }), [e21])).toBe(e21);
  });

  it("resolves a path to the arrow of its last move", () => {
    expect(
      refTarget(at(21).game, e21, { kind: "path", sans: ["Qc7", "g4"] })?.arrow,
    ).toEqual(["g2", "g4"]);
  });

  it("gives nothing for a game move outside the game", () => {
    expect(refTarget(at(21).game, e21, { kind: "game", ply: 32 })).toBeNull();
    expect(
      refTarget(at(21).game, e21, { kind: "game", ply: 31 }),
    ).not.toBeNull();
  });

  it("leaves the state alone for an illegal path", () => {
    const state = at(21);
    expect(play(state, ["Qc7", "Qh1"])).toBe(state);
    expect(
      refTarget(state.game, e21, { kind: "path", sans: ["g4"] }),
    ).toBeNull();
  });

  it("shows a line at its first move, and it stays pressed while the Player walks it", () => {
    let state = show(at(30), best);
    expect(state.cursor).toEqual({ ply: 21, step: 1 });
    for (const step of [1, 2, 3, 0])
      expect(
        pressed(reviewReducer(state, { type: "selectLine", step }), 21, best),
      ).toBe(true);
    state = reviewReducer(state, { type: "nav", to: "end" });
    expect(pressed(state, 21, best)).toBe(true);
    expect(pressed(state, 21, ["a5", "Ng3"])).toBe(false);
    expect(pressed(state, 22, best)).toBe(false);
    expect(pressed(at(21), 21, best)).toBe(false);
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
    expect(pressed(show(later, best), 21, best)).toBe(true);
  });

  it("releases the badge when a piece move cuts the line, or another badge replaces it", () => {
    const state = show(at(21), best);
    const cut = act(state, move("g2", "g4"));
    expect(pressed(cut, 21, best)).toBe(false);
    const other = show(state, ["Qc7", "g4"]);
    expect(pressed(other, 21, best)).toBe(false);
    expect(pressed(other, 21, ["Qc7", "g4"])).toBe(true);
  });

  it("leaves the state alone for an illegal line", () => {
    const state = at(21);
    expect(show(state, ["g4"])).toBe(state);
  });
});

describe("boardMarks with a hover", () => {
  it("draws an orange arrow for a move and a square fill for a square", () => {
    expect(
      boardMarks(null, { kind: "move", from: "a7", to: "a5" }).arrows,
    ).toEqual([{ from: "a7", to: "a5", kind: "ref" }]);
    expect(boardMarks(null, { kind: "square", square: "d8" })).toEqual({
      arrows: [],
      squares: [{ square: "d8", kind: "hover" }],
    });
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
    expect(moveListView(state, explained).open).toBe(14);
    expect(moveListView(at(2)).open).toBeNull();
  });

  it("looks a Moment up by the move list cell of its move", () => {
    const { momentAt } = moveListView(at(2), explained, moments);
    expect(momentAt.get(14)).toBe(moments[0]);
    expect(momentAt.get(21)).toBe(moments[1]);
    expect(momentAt.get(13)).toBeUndefined();
  });

  it("gives the rail the Moment, the next Moment and the shown line", () => {
    const state = act(at(2), open(13), {
      type: "showLine",
      from: 13,
      sans: ["a6"],
    });
    const rail = reviewView(state, explained, moments).rail;
    expect(rail).toEqual({
      kind: "explanation",
      explanation: explained[1],
      moment: moments[0],
      next: moments[1],
      line: { from: 13, sans: ["a6"] },
    });
  });
});
