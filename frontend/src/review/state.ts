import type { Key } from "@lichess-org/chessground/types";
import { gamePositions, playFrom, sanOf, type Position } from "./positions";

export type Color = "white" | "black";
export type Cursor = { ply: number; step: number };
export type Line = { from: number; sans: string[]; positions: Position[] };
export type ReviewState = {
  game: Position[];
  line: Line | null;
  cursor: Cursor;
  orientation: Color;
};

export type Action =
  | { type: "nav"; to: "start" | "back" | "forward" | "end" }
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
  };
}

export const currentPosition = (state: ReviewState): Position =>
  state.line
    ? state.line.positions[state.cursor.step]
    : state.game[state.cursor.ply];

export const currentGamePly = (state: ReviewState): number | null =>
  state.line === null && state.cursor.ply > 0 ? state.cursor.ply : null;

export const currentLineStep = (state: ReviewState): number | null =>
  state.line && state.cursor.step > 0 ? state.cursor.step : null;

function goGame(state: ReviewState, ply: number): ReviewState {
  if (state.line === null && state.cursor.ply === ply) return state;
  return { ...state, line: null, cursor: { ply, step: 0 } };
}

export function setLine(
  state: ReviewState,
  from: number,
  sans: string[],
  step: number,
): ReviewState {
  if (sans.length === 0) return goGame(state, from);
  const positions = playFrom(state.game[from].fen, sans);
  return {
    ...state,
    line: { from, sans, positions },
    cursor: { ply: from, step },
  };
}

export function extendLine(
  state: ReviewState,
  sans: string[],
  step = 1,
): ReviewState {
  const base = state.line ? state.line.sans.slice(0, state.cursor.step) : [];
  return setLine(
    state,
    state.line?.from ?? state.cursor.ply,
    [...base, ...sans],
    base.length + step,
  );
}

function navTarget(
  ply: number,
  last: number,
  to: "start" | "back" | "forward" | "end",
): number {
  switch (to) {
    case "start":
      return 0;
    case "back":
      return Math.max(0, ply - 1);
    case "forward":
      return Math.min(last, ply + 1);
    case "end":
      return last;
  }
}

export function followGame(
  state: ReviewState,
  from: number,
  sans: string[],
): ReviewState {
  let k = 0;
  while (k < sans.length && sans[k] === state.game[from + k + 1]?.san) k++;
  if (k === sans.length) return goGame(state, from + k);
  return setLine(state, from + k, sans.slice(k), sans.length - k);
}

function lineNav(
  state: ReviewState,
  line: Line,
  to: "start" | "back" | "forward" | "end",
): ReviewState {
  const { step } = state.cursor;
  if (to === "back" && step === 0) return goGame(state, line.from);
  const target = {
    start: 0,
    back: step - 1,
    forward: Math.min(line.sans.length, step + 1),
    end: line.sans.length,
  }[to];
  if (target === step) return state;
  return { ...state, cursor: { ply: line.from, step: target } };
}

export function reviewReducer(state: ReviewState, action: Action): ReviewState {
  const last = state.game.length - 1;
  switch (action.type) {
    case "nav":
      if (state.line) return lineNav(state, state.line, action.to);
      return goGame(state, navTarget(state.cursor.ply, last, action.to));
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
      return extendLine(state, action.sans, 1);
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
