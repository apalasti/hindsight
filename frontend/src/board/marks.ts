import type { Key } from "@lichess-org/chessground/types";
import type { Color } from "@/chess/position";

export type Arrow = { from: Key; to: Key; kind: "ghost" | "ref" };
export type SquareFill = { square: Key; kind: "key" | "hover" };
export type Marks = { arrows: Arrow[]; squares: SquareFill[] };

export const NO_MARKS: Marks = { arrows: [], squares: [] };

export const ARROW_STYLE = {
  ghost: { color: "rgba(80,150,215,.55)", shaft: 0.14, head: 0.36, half: 0.24 },
  ref: { color: "rgba(255,170,0,.85)", shaft: 0.2, head: 0.44, half: 0.3 },
} as const;

type Point = [number, number];

const FILES = "abcdefgh";

function centre(square: Key, orientation: Color): Point {
  const file = FILES.indexOf(square[0]);
  const rank = Number(square[1]) - 1;
  return orientation === "white"
    ? [file + 0.5, 7 - rank + 0.5]
    : [7 - file + 0.5, rank + 0.5];
}

export function arrowShape(
  arrow: Arrow,
  orientation: Color,
): { shaft: Point[]; head: Point[] } {
  const style = ARROW_STYLE[arrow.kind];
  const from = centre(arrow.from, orientation);
  const to = centre(arrow.to, orientation);
  const dx = to[0] - from[0];
  const dy = to[1] - from[1];
  const knight = Math.abs(dx * dy) === 2;
  const corner: Point | null = knight
    ? Math.abs(dy) === 2
      ? [from[0], to[1]]
      : [to[0], from[1]]
    : null;
  const before = corner ?? from;
  const length = Math.hypot(to[0] - before[0], to[1] - before[1]);
  const ux = (to[0] - before[0]) / length;
  const uy = (to[1] - before[1]) / length;
  const tip: Point = [to[0] - ux * 0.08, to[1] - uy * 0.08];
  const base: Point = [tip[0] - ux * style.head, tip[1] - uy * style.head];
  const head: Point[] = [
    tip,
    [base[0] - uy * style.half, base[1] + ux * style.half],
    [base[0] + uy * style.half, base[1] - ux * style.half],
  ];
  const end: Point = [
    tip[0] - ux * style.head * 0.5,
    tip[1] - uy * style.head * 0.5,
  ];
  return { shaft: corner ? [from, corner, end] : [from, end], head };
}

export const arrowKey = (a: Arrow) => `${a.from}${a.to}${a.kind}`;

export function visibleArrows(arrows: Arrow[]): Arrow[] {
  const seen = new Set<string>();
  const unique = arrows.filter((a) => {
    if (seen.has(arrowKey(a))) return false;
    seen.add(arrowKey(a));
    return true;
  });
  const refs = new Set(
    unique.filter((a) => a.kind === "ref").map((a) => `${a.from}${a.to}`),
  );
  return unique
    .filter((a) => a.kind === "ref" || !refs.has(`${a.from}${a.to}`))
    .sort((a, b) => Number(b.kind === "ghost") - Number(a.kind === "ghost"));
}
