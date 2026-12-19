import type { Color } from "@/chess/position";
import { playerShare } from "@/engine/evalBar";
import { formatScore, type Score } from "@/engine/uci";

const COLOURS = {
  white: { empty: "#3a3733", fill: "#ece8e1", label: "#444" },
  black: { empty: "#ece8e1", fill: "#2b2926", label: "#bbb" },
};

export function EvalBar({
  score,
  player,
}: {
  score: Score | null;
  player: Color;
}) {
  const colours = COLOURS[player];
  return (
    <div
      data-testid="eval-bar"
      className="relative w-5 shrink-0 overflow-hidden rounded-[3px]"
      style={{ background: score ? colours.empty : "var(--color-panel-2)" }}
    >
      {score && (
        <>
          <div
            className="absolute inset-x-0 bottom-0 transition-[height] duration-300 ease-[ease]"
            style={{
              height: `${playerShare(score, player)}%`,
              background: colours.fill,
            }}
          />
          <div className="absolute inset-x-0 top-1/2 h-px bg-[rgba(220,100,80,.55)]" />
          <div
            className="absolute inset-x-0 bottom-[5px] text-center text-[9px] font-bold tracking-[-.5px] tabular-nums"
            style={{ color: colours.label }}
          >
            {formatScore(score)}
          </div>
        </>
      )}
    </div>
  );
}
