import type { Key } from "@lichess-org/chessground/types";
import {
  gamePositions,
  playFrom,
  sanOf,
  type Color,
  type Position,
} from "@/chess/position";
import type { Marks } from "@/board/marks";
import type { Explanation, Moment } from "@/api/types";
import type { Best } from "@/engine/view";
import type { Ref } from "./rail/ref";

export type Nav = "start" | "back" | "forward" | "end";
type Cursor = { ply: number; step: number };
type Line = { from: number; sans: string[]; positions: Position[] };
export type ReviewState = {
  game: Position[];
  line: Line | null;
  cursor: Cursor;
  orientation: Color;
  anchor: number;
  pinned: number | null;
};

export type Action =
  | { type: "nav"; to: Nav }
  | { type: "select"; ply: number }
  | { type: "pieceMove"; from: Key; to: Key }
  | { type: "selectLine"; step: number }
  | { type: "playLine"; sans: string[] }
  | { type: "playPath"; from: number; sans: string[] }
  | { type: "showLine"; from: number; sans: string[] }
  | { type: "openMoment"; ply: number }
  | { type: "flip" };

export function initReview({
  sans,
  player,
  open,
}: {
  sans: string[];
  player: Color;
  open?: number;
}): ReviewState {
  const base: ReviewState = {
    game: gamePositions(sans),
    line: null,
    cursor: { ply: 0, step: 0 },
    orientation: player,
    anchor: 0,
    pinned: null,
  };
  return open === undefined
    ? base
    : reviewReducer(base, { type: "openMoment", ply: open });
}

export const momentPly = (
  moments: Moment[],
  m: number | undefined,
): number | undefined => (m === undefined ? undefined : moments[m]?.ply);

export const nextMoment = (moments: Moment[], ply: number): Moment | null =>
  moments.find((moment) => moment.ply > ply) ?? null;

export const currentPosition = (state: ReviewState): Position =>
  state.line
    ? state.line.positions[state.cursor.step]
    : state.game[state.cursor.ply];

function goGame(state: ReviewState, ply: number): ReviewState {
  if (state.line === null && state.cursor.ply === ply) return state;
  return {
    ...state,
    line: null,
    cursor: { ply, step: 0 },
    anchor: ply,
    pinned: ply === state.anchor ? state.pinned : null,
  };
}

function extendLine(state: ReviewState, sans: string[]): ReviewState {
  const from = state.line?.from ?? state.cursor.ply;
  const kept = state.line ? state.line.sans.slice(0, state.cursor.step) : [];
  const all = [...kept, ...sans];
  return {
    ...state,
    line: { from, sans: all, positions: playFrom(state.game[from].fen, all) },
    cursor: { ply: from, step: kept.length + 1 },
  };
}

function tryPlay(
  state: ReviewState,
  from: number,
  sans: string[],
): Position[] | null {
  try {
    return playFrom(state.game[from].fen, sans);
  } catch {
    return null;
  }
}

function playPath(
  state: ReviewState,
  from: number,
  sans: string[],
): ReviewState {
  const positions = tryPlay(state, from, sans);
  if (positions === null) return state;
  let k = 0;
  while (
    k < sans.length &&
    positions[k + 1].san === state.game[from + k + 1]?.san
  )
    k++;
  const ply = from + k;
  if (k === sans.length)
    return { ...state, line: null, cursor: { ply, step: 0 } };
  const rest = sans.slice(k);
  return {
    ...state,
    line: { from: ply, sans: rest, positions: positions.slice(k) },
    cursor: { ply, step: rest.length },
  };
}

function showLine(
  state: ReviewState,
  from: number,
  sans: string[],
): ReviewState {
  const positions = tryPlay(state, from, sans);
  if (positions === null) return state;
  return {
    ...state,
    line: { from, sans, positions },
    cursor: { ply: from, step: 1 },
  };
}

const TARGET: Record<Nav, (at: number, last: number) => number> = {
  start: () => 0,
  back: (at) => Math.max(0, at - 1),
  forward: (at, last) => Math.min(last, at + 1),
  end: (_, last) => last,
};

function lineNav(state: ReviewState, line: Line, to: Nav): ReviewState {
  const { step } = state.cursor;
  if (to === "back" && step === 0) return goGame(state, line.from);
  const target = TARGET[to](step, line.sans.length);
  if (target === step) return state;
  return { ...state, cursor: { ply: line.from, step: target } };
}

export function reviewReducer(state: ReviewState, action: Action): ReviewState {
  switch (action.type) {
    case "nav":
      if (state.line) return lineNav(state, state.line, action.to);
      return goGame(
        state,
        TARGET[action.to](state.cursor.ply, state.game.length - 1),
      );
    case "select":
      return goGame(state, action.ply);
    case "selectLine":
      if (!state.line) return state;
      return { ...state, cursor: { ply: state.line.from, step: action.step } };
    case "pieceMove": {
      const san = sanOf(currentPosition(state).fen, action.from, action.to);
      if (san === null) return state;
      if (state.line === null && state.game[state.cursor.ply + 1]?.san === san)
        return goGame(state, state.cursor.ply + 1);
      return extendLine(state, [san]);
    }
    case "playLine":
      return action.sans.length === 0 ? state : extendLine(state, action.sans);
    case "playPath":
      return playPath(state, action.from, action.sans);
    case "showLine":
      return showLine(state, action.from, action.sans);
    case "openMoment":
      return {
        ...state,
        line: null,
        cursor: { ply: action.ply, step: 0 },
        anchor: action.ply,
        pinned: action.ply,
      };
    case "flip":
      return {
        ...state,
        orientation: state.orientation === "white" ? "black" : "white",
      };
    default: {
      const never: never = action;
      return never;
    }
  }
}

export function moveListView(
  state: ReviewState,
  owner: Explanation | null = null,
): {
  ply: number | null;
  open: number | null;
  line: { from: number; sans: string[] } | null;
  lineStep: number | null;
} {
  const { line, cursor } = state;
  return {
    ply: line === null && cursor.ply > 0 ? cursor.ply : null,
    line: line && { from: line.from, sans: line.sans },
    lineStep: line && cursor.step > 0 ? cursor.step : null,
    open: owner && owner.ply + 1,
  };
}

export type Target = { from: number; sans: string[]; arrow: [Key, Key] };
export type Hover =
  { kind: "move"; from: Key; to: Key } | { kind: "square"; square: Key };

export function refTarget(
  state: ReviewState,
  explanation: Explanation,
  ref: Ref,
): Target | null {
  let from: number;
  let sans: string[];
  if (ref.kind === "path") {
    from = explanation.ply;
    sans = ref.sans;
  } else if (ref.kind === "game") {
    if (ref.ply < 0 || ref.ply >= state.game.length - 1) return null;
    from = 0;
    sans = state.game.slice(1, ref.ply + 2).map((p) => p.san as string);
  } else {
    return null;
  }
  const positions = tryPlay(state, from, sans);
  const arrow = positions?.[positions.length - 1].lastMove;
  return arrow ? { from, sans, arrow } : null;
}

export function linePressed(
  state: ReviewState,
  from: number,
  sans: string[],
): boolean {
  const { line } = state;
  return (
    line !== null &&
    line.from === from &&
    line.sans.length === sans.length &&
    line.sans.every((san, i) => san === sans[i])
  );
}

export function boardMarks(
  _state: ReviewState,
  best: Best | null,
  hover: Hover | null = null,
): Marks {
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

export function ownerOf(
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

export type Anchor = { ply: number | null; explanation: string | null };

export function feedbackAnchor(
  state: ReviewState,
  explanations: Explanation[],
): Anchor {
  return {
    ply: state.line ? null : state.cursor.ply,
    explanation: ownerOf(state, explanations)?.id ?? null,
  };
}

export type RailView =
  | { kind: "explanation"; explanation: Explanation }
  | { kind: "start" }
  | { kind: "explain"; ply: number }
  | { kind: "empty" };

export function railView(
  state: ReviewState,
  explanations: Explanation[],
): RailView {
  const explanation = ownerOf(state, explanations);
  if (explanation) return { kind: "explanation", explanation };
  if (state.line === null) {
    if (state.cursor.ply === 0) return { kind: "start" };
    return { kind: "explain", ply: state.cursor.ply - 1 };
  }
  return { kind: "empty" };
}
