import type { Color } from "@/chess/position";

export type Kind = "miss" | "blunder" | "mistake" | "tricky";

export type Block =
  | { type: "text"; text: string }
  | {
      type: "line";
      id: string;
      label: string;
      moves: { san: string; note?: string; weak?: boolean }[];
    };

export type Section = { id: string; heading: string; blocks: Block[] };

export type Explanation = {
  v: 1;
  id: string;
  game: string;
  ply: number;
  move: string;
  side: "player" | "opponent";
  sections: Section[];
  by: { model: string; engine: string; depth: number };
};

export type Moment = { ply: number; kind: Kind };

export type Side = { name: string; rating: number | null };

export type Result = "1-0" | "0-1" | "1/2-1/2" | "*";

export type Review = {
  game: {
    id: string;
    url: string | null;
    white: Side;
    black: Side;
    player: Color;
    timeControl: string;
    date: string;
    result: Result;
    moves: { san: string; clock: number | null }[];
  };
  moments: Moment[];
  explanations: Explanation[];
};
