import type { Key } from "@lichess-org/chessground/types";
import {
  gamePositions,
  playFrom,
  tryPlayFrom,
  sanOf,
  type Color,
  type Position,
} from "@/chess/position";

export type Nav = "start" | "back" | "forward" | "end";
export type Hover =
  { kind: "move"; from: Key; to: Key } | { kind: "square"; square: Key };
type Cursor = { ply: number; step: number };
type Line = { from: number; sans: string[]; positions: Position[] };
export type ReviewState = {
  game: Position[];
  line: Line | null;
  cursor: Cursor;
  orientation: Color;
  anchor: number;
  pinned: number | null;
  hover: Hover | null;
};

type StepAction = Exclude<Action, { type: "hover" }>;

export type Action =
  | { type: "nav"; to: Nav }
  | { type: "select"; ply: number }
  | { type: "pieceMove"; from: Key; to: Key }
  | { type: "selectLine"; step: number }
  | { type: "playLine"; sans: string[] }
  | { type: "playPath"; from: number; sans: string[] }
  | { type: "showLine"; from: number; sans: string[] }
  | { type: "openMoment"; ply: number }
  | { type: "flip" }
  | { type: "hover"; hover: Hover | null };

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
    hover: null,
  };
  return open === undefined
    ? base
    : reviewReducer(base, { type: "openMoment", ply: open });
}

export const currentPosition = (state: ReviewState): Position =>
  state.line
    ? state.line.positions[state.cursor.step]
    : state.game[state.cursor.ply];

function goGame(state: ReviewState, ply: number): ReviewState {
  if (state.line === null && state.cursor.ply === ply && state.anchor === ply)
    return state;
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

function playPath(
  state: ReviewState,
  from: number,
  sans: string[],
): ReviewState {
  const positions = tryPlayFrom(state.game[from].fen, sans);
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
  const positions = tryPlayFrom(state.game[from].fen, sans);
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
  if (action.type === "hover") return { ...state, hover: action.hover };
  const next = step(state, action);
  if (next === state || next.hover === null || action.type === "flip")
    return next;
  return { ...next, hover: null };
}

function step(state: ReviewState, action: StepAction): ReviewState {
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
