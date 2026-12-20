import type { Key } from "@lichess-org/chessground/types";
import type { Explanation } from "@/api/types";
import {
  initReview,
  reviewReducer,
  type Action,
  type Nav,
  type ReviewState,
} from "@/review/state";
import { reviewView } from "@/review/view";

export const act = (state: ReviewState, ...actions: Action[]) =>
  actions.reduce(reviewReducer, state);
export const move = (from: Key, to: Key): Action => ({
  type: "pieceMove",
  from,
  to,
});
export const nav = (to: Nav): Action => ({
  type: "nav",
  to,
});

export const long = [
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

export const expl = (ply: number): Explanation => ({
  v: 1,
  id: `g:${ply}:${long[ply]}`,
  game: "g",
  ply,
  move: long[ply],
  side: "player",
  sections: [],
  by: { model: "m", engine: "e", depth: 1 },
});
export const at = (ply: number) =>
  reviewReducer(initReview({ sans: long, player: "black" }), {
    type: "select",
    ply,
  });

export const moveListView = (state: ReviewState) =>
  reviewView(state, [], []).moveList;
