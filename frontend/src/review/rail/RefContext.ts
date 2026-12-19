import { createContext } from "react";
import type { Hover, Target } from "../state";
import type { Ref } from "./ref";

export type RefApi = {
  resolve: (ref: Ref) => Target | null;
  hover: (hover: Hover | null) => void;
  play: (target: Target) => void;
};

export const RefContext = createContext<RefApi>({
  resolve: () => null,
  hover: () => {},
  play: () => {},
});
