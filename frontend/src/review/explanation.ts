import type { Explanation, Review } from "@/api/types";

export function moveLabel(ply: number, san: string): string {
  const number = Math.floor(ply / 2) + 1;
  return `${number}${ply % 2 === 0 ? "." : "..."}${san}`;
}

function formatClock(seconds: number): string {
  const whole = Math.floor(seconds);
  const hours = Math.floor(whole / 3600);
  const minutes = Math.floor((whole % 3600) / 60);
  const rest = String(whole % 60).padStart(2, "0");
  return hours > 0
    ? `${hours}:${String(minutes).padStart(2, "0")}:${rest}`
    : `${minutes}:${rest}`;
}

export function clockLine(game: Review["game"], ply: number): string {
  const base = Number.parseInt(game.timeControl, 10);
  const before = (parity: number) => {
    for (let i = ply - 1; i >= 0; i--) {
      const clock = game.moves[i].clock;
      if (i % 2 === parity && clock !== null) return formatClock(clock);
    }
    return Number.isNaN(base) ? "?" : formatClock(base);
  };
  const youParity = game.player === "white" ? 0 : 1;
  const other = game.player === "white" ? "Black" : "White";
  return `You ${before(youParity)} · ${other} ${before(1 - youParity)}`;
}

export function withExplanation(
  review: Review,
  explanation: Explanation,
): Review {
  const others = review.explanations.filter((e) => e.ply !== explanation.ply);
  return {
    ...review,
    explanations: [...others, explanation].sort((a, b) => a.ply - b.ply),
  };
}
