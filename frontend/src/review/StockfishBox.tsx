import { useState } from "react";
import { Switch } from "@/components/ui/switch";
import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import type { EngineView } from "@/engine/view";
import { formatScore, pillSide } from "@/engine/uci";

const SLOTS = [0, 1, 2];

export function StockfishBox({
  lines,
  depth,
  fresh,
  on,
  onToggle,
  onPlayLine,
}: Pick<EngineView, "lines" | "depth" | "fresh"> & {
  on: boolean;
  onToggle(on: boolean): void;
  onPlayLine(sans: string[]): void;
}) {
  const [boxOpen, setBoxOpen] = useState(false);
  const [overDepth, setOverDepth] = useState(false);

  return (
    <Tooltip
      open={depth !== null && boxOpen && !overDepth}
      onOpenChange={setBoxOpen}
    >
      <TooltipTrigger asChild>
        <div className="h-[118px] shrink-0 overflow-hidden rounded-md bg-panel px-2.5 pb-1.5">
          <div className="flex h-8 items-center justify-between">
            <label className="flex items-center gap-2 text-xs font-semibold">
              <Switch size="sm" checked={on} onCheckedChange={onToggle} />
              Stockfish
            </label>
            <Tooltip>
              <TooltipTrigger asChild>
                <span
                  data-testid="engine-depth"
                  className="font-mono text-[11px] text-faint"
                  onPointerEnter={() => setOverDepth(true)}
                  onPointerLeave={() => setOverDepth(false)}
                >
                  {depth !== null ? `depth ${depth}` : ""}
                </span>
              </TooltipTrigger>
              <TooltipContent>+ = White is better</TooltipContent>
            </Tooltip>
          </div>
          {SLOTS.map((i) => {
            const line = lines[i];
            const playable = fresh && line !== undefined && line.sans.length > 0;
            return (
              <div
                key={i}
                data-testid="engine-row"
                onClick={playable ? () => onPlayLine(line.sans) : undefined}
                className={`group flex h-[25px] items-center gap-2 border-t border-line font-mono text-xs ${playable ? "cursor-pointer" : ""}`}
              >
                {line && (
                  <>
                    <span
                      className={`w-[46px] shrink-0 rounded-[3px] text-center text-[11px] leading-[17px] ${
                        pillSide(line.score) === "white"
                          ? "bg-[#e6e2db] text-[#1a1917]"
                          : "bg-[#0f0e0c] text-[#d8d3cb]"
                      }`}
                    >
                      {formatScore(line.score)}
                    </span>
                    <span className="min-w-0 flex-1 truncate text-muted-foreground group-hover:text-strong">
                      {line.sans.join(" ")}
                    </span>
                  </>
                )}
              </div>
            );
          })}
        </div>
      </TooltipTrigger>
      <TooltipContent>
        Faint blue arrow = engine's best move for the position on the board.
      </TooltipContent>
    </Tooltip>
  );
}
