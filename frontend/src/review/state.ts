import type { Key } from "@lichess-org/chessground/types";
import {
  gamePositions,
  playFrom,
  sanOf,
  type Color,
  type Position,
} from "@/chess/position";
import type { Marks } from "@/board/marks";
import type { Explanation } from "@/api/types";
import type { Best } from "@/engine/view";

export type Nav = "start" | "back" | "forward" | "end";
type Cursor = { ply: number; step: number };
type Line = { from: number; sans: string[]; positions: Position[] };
export type ReviewState = {
  game: Position[];
  line: Line | null;
  cursor: Cursor;
  orientation: Color;
  anchor: number;
};

export type Action =
  | { type: "nav"; to: Nav }
  | { type: "select"; ply: number }
  | { type: "pieceMove"; from: Key; to: Key }
  | { type: "selectLine"; step: number }
  | { type: "playLine"; sans: string[] }
  | { type: "flip" };

export function initReview({
  sans,
  player,
}: {
  sans: string[];
  player: Color;
}): ReviewState {
  return {
    game: gamePositions(sans),
    line: null,
    cursor: { ply: 0, step: 0 },
    orientation: player,
    anchor: 0,
  };
}

export const currentPosition = (state: ReviewState): Position =>
  state.line
    ? state.line.positions[state.cursor.step]
    : state.game[state.cursor.ply];

function goGame(state: ReviewState, ply: number): ReviewState {
  if (state.line === null && state.cursor.ply === ply) return state;
  return { ...state, line: null, cursor: { ply, step: 0 }, anchor: ply };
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

export function moveListView(state: ReviewState): {
  ply: number | null;
  line: { from: number; sans: string[] } | null;
  lineStep: number | null;
} {
  const { line, cursor } = state;
  return {
    ply: line === null && cursor.ply > 0 ? cursor.ply : null,
    line: line && { from: line.from, sans: line.sans },
    lineStep: line && cursor.step > 0 ? cursor.step : null,
  };
}

export function boardMarks(_state: ReviewState, best: Best | null): Marks {
  return {
    arrows: best ? [{ from: best.from, to: best.to, kind: "ghost" }] : [],
    squares: [],
  };
}

export function ownerOf(
  state: ReviewState,
  explanations: Explanation[],
): Explanation | null {
  const near = explanations.filter(
    (e) => e.ply === state.anchor || e.ply === state.anchor - 1,
  );
  return near.reduce<Explanation | null>(
    (first, e) => (first === null || e.ply < first.ply ? e : first),
    null,
  );
}

export type RailView =
  | { kind: "explanation"; explanation: Explanation }
  | { kind: "start" }
  | { kind: "empty" };

export function railView(
  state: ReviewState,
  explanations: Explanation[],
): RailView {
  const explanation = ownerOf(state, explanations);
  if (explanation) return { kind: "explanation", explanation };
  if (state.line === null && state.cursor.ply === 0) return { kind: "start" };
  return { kind: "empty" };
}
