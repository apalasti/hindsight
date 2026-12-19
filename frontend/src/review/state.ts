import { gamePositions, type Position } from "./positions";

export type Color = "white" | "black";
export type Cursor = { ply: number; step: number };
export type ReviewState = {
  game: Position[];
  cursor: Cursor;
  orientation: Color;
};

export type Action =
  | { type: "nav"; to: "start" | "back" | "forward" | "end" }
  | { type: "select"; ply: number }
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
    cursor: { ply: 0, step: 0 },
    orientation: player,
  };
}

export const currentPosition = (state: ReviewState): Position =>
  state.game[state.cursor.ply];

export const currentGamePly = (state: ReviewState): number | null =>
  state.cursor.step === 0 && state.cursor.ply > 0 ? state.cursor.ply : null;

function goGame(state: ReviewState, ply: number): ReviewState {
  if (state.cursor.ply === ply && state.cursor.step === 0) return state;
  return { ...state, cursor: { ply, step: 0 } };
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

export function reviewReducer(state: ReviewState, action: Action): ReviewState {
  const last = state.game.length - 1;
  switch (action.type) {
    case "nav":
      return goGame(state, navTarget(state.cursor.ply, last, action.to));
    case "select":
      return goGame(state, action.ply);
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
