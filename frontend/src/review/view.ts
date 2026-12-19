import type { Key } from "@lichess-org/chessground/types";
import type { Explanation, Moment } from "@/api/types";
import type { Marks } from "@/board/marks";
import { tryPlayFrom, type Position } from "@/chess/position";
import type { Best } from "@/engine/view";
import type { Ref } from "./ref";
import type { Hover, ReviewState } from "./state";

export type Target = { from: number; sans: string[]; arrow: [Key, Key] };
export type ShownLine = { from: number; sans: string[] };
export type Anchor = { ply: number | null; explanation: string | null };

export type RailView =
  | {
      kind: "explanation";
      explanation: Explanation;
      moment: Moment | null;
      next: Moment | null;
      line: ShownLine | null;
    }
  | { kind: "start" }
  | { kind: "explain"; ply: number }
  | { kind: "empty" };

export type MoveListView = {
  ply: number | null;
  open: number | null;
  line: ShownLine | null;
  lineStep: number | null;
  momentAt: ReadonlyMap<number, Moment>;
};

export type ReviewView = {
  rail: RailView;
  moveList: MoveListView;
  anchor: Anchor;
};

export const momentPly = (
  moments: Moment[],
  m: number | undefined,
): number | undefined => (m === undefined ? undefined : moments[m]?.ply);

export const nextMoment = (moments: Moment[], ply: number): Moment | null =>
  moments.find((moment) => moment.ply > ply) ?? null;

function ownerOf(
  state: ReviewState,
  explanations: Explanation[],
): Explanation | null {
  const pinned = explanations.find((e) => e.ply === state.pinned);
  if (pinned) return pinned;
  const near = explanations.filter(
    (e) => e.ply === state.anchor || e.ply === state.anchor - 1,
  );
  return near.reduce<Explanation | null>(
    (first, e) => (first === null || e.ply < first.ply ? e : first),
    null,
  );
}

function railOf(
  state: ReviewState,
  owner: Explanation | null,
  moments: Moment[],
): RailView {
  if (owner) {
    const moment = moments.find((m) => m.ply === owner.ply) ?? null;
    return {
      kind: "explanation",
      explanation: owner,
      moment,
      next: moment && nextMoment(moments, moment.ply),
      line: state.line && { from: state.line.from, sans: state.line.sans },
    };
  }
  if (state.line === null) {
    if (state.cursor.ply === 0) return { kind: "start" };
    return { kind: "explain", ply: state.cursor.ply - 1 };
  }
  return { kind: "empty" };
}

function moveListOf(
  state: ReviewState,
  owner: Explanation | null,
  moments: Moment[],
): MoveListView {
  const { line, cursor } = state;
  return {
    ply: line === null && cursor.ply > 0 ? cursor.ply : null,
    line: line && { from: line.from, sans: line.sans },
    lineStep: line && cursor.step > 0 ? cursor.step : null,
    open: owner && owner.ply + 1,
    momentAt: new Map(moments.map((m) => [m.ply + 1, m])),
  };
}

export function reviewView(
  state: ReviewState,
  explanations: Explanation[],
  moments: Moment[],
): ReviewView {
  const owner = ownerOf(state, explanations);
  return {
    rail: railOf(state, owner, moments),
    moveList: moveListOf(state, owner, moments),
    anchor: {
      ply: state.line ? null : state.cursor.ply,
      explanation: owner?.id ?? null,
    },
  };
}

export function refTarget(
  game: Position[],
  explanation: Explanation,
  ref: Ref,
): Target | null {
  let from: number;
  let sans: string[];
  if (ref.kind === "path") {
    from = explanation.ply;
    sans = ref.sans;
  } else if (ref.kind === "game") {
    if (ref.ply < 0 || ref.ply >= game.length - 1) return null;
    from = 0;
    sans = game.slice(1, ref.ply + 2).map((p) => p.san as string);
  } else {
    return null;
  }
  const positions = tryPlayFrom(game[from].fen, sans);
  const arrow = positions?.[positions.length - 1].lastMove;
  return arrow ? { from, sans, arrow } : null;
}

export function linePressed(
  line: ShownLine | null,
  from: number,
  sans: string[],
): boolean {
  return (
    line !== null &&
    line.from === from &&
    line.sans.length === sans.length &&
    line.sans.every((san, i) => san === sans[i])
  );
}

export function boardMarks(best: Best | null, hover: Hover | null): Marks {
  const arrows: Marks["arrows"] = best
    ? [{ from: best.from, to: best.to, kind: "ghost" }]
    : [];
  const squares: Marks["squares"] = [];
  if (hover?.kind === "move")
    arrows.push({ from: hover.from, to: hover.to, kind: "ref" });
  if (hover?.kind === "square")
    squares.push({ square: hover.square, kind: "hover" });
  return { arrows, squares };
}
