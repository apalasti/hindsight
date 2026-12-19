import type { Color } from "@/chess/position";
import type { Score } from "./uci";

const MATE = 10000;

export function playerShare(white: Score, player: Color): number {
  const whiteCp =
    "cp" in white
      ? white.cp
      : Math.sign(white.mate) * (MATE - Math.abs(white.mate));
  const cp = player === "white" ? whiteCp : -whiteCp;
  return 50 + 50 * (2 / (1 + Math.exp(-0.00368208 * cp)) - 1);
}
