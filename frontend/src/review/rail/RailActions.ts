import { createContext } from "react";
import type { Ref } from "../ref";
import type { Hover } from "../state";
import type { Target } from "../view";

export type RailActions = {
  resolve: (ref: Ref) => Target | null;
  play: (target: Target) => void;
  showLine: (from: number, sans: string[]) => void;
  openMoment: (ply: number) => void;
  hover: (hover: Hover | null) => void;
};

export const RailActionsContext = createContext<RailActions>({
  resolve: () => null,
  play: () => {},
  showLine: () => {},
  openMoment: () => {},
  hover: () => {},
});
