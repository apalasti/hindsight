import {
  ArrowDownUp,
  ChevronFirst,
  ChevronLast,
  ChevronLeft,
  ChevronRight,
} from "lucide-react";
import type { Dispatch } from "react";
import { Button } from "@/components/ui/button";
import type { Action } from "./state";

const nav = [
  {
    to: "start",
    title: "Start (Home)",
    Icon: ChevronFirst,
    round: "rounded-l-[5px]",
  },
  { to: "back", title: "Back (←)", Icon: ChevronLeft, round: "" },
  { to: "forward", title: "Forward (→)", Icon: ChevronRight, round: "" },
  {
    to: "end",
    title: "End (End)",
    Icon: ChevronLast,
    round: "rounded-r-[5px]",
  },
] as const;

const button =
  "h-8 rounded-none bg-panel text-muted-foreground hover:bg-panel-2 hover:text-strong";

export function Controls({ dispatch }: { dispatch: Dispatch<Action> }) {
  return (
    <div className="flex h-8 shrink-0 items-center gap-2 pl-7">
      <div className="flex gap-px">
        {nav.map(({ to, title, Icon, round }) => (
          <Button
            key={to}
            variant="ghost"
            title={title}
            aria-label={title}
            className={`${button} px-4 ${round}`}
            onClick={() => dispatch({ type: "nav", to })}
          >
            <Icon className="size-3.5" />
          </Button>
        ))}
      </div>
      <Button
        variant="ghost"
        title="Flip board (f)"
        aria-label="Flip board (f)"
        className={`${button} rounded-[5px] px-3`}
        onClick={() => dispatch({ type: "flip" })}
      >
        <ArrowDownUp className="size-3.5" />
      </Button>
      <div className="ml-auto flex items-center gap-2 text-[12px] text-faint">
        <svg width="18" height="4" viewBox="0 0 18 4" aria-hidden>
          <rect width="12" height="2" y="1" fill="rgba(80,150,215,.7)" />
          <polygon points="11,0 18,2 11,4" fill="rgba(80,150,215,.7)" />
        </svg>
        Stockfish's best move
      </div>
    </div>
  );
}
