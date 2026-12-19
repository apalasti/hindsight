import { useEffect, useMemo } from "react";
import type { Dispatch } from "react";
import type { Explanation, Moment, Review } from "@/api/types";
import { Button } from "@/components/ui/button";
import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import { clockLine, moveLabel } from "../explanation";
import {
  linePressed,
  refTarget,
  type Action,
  type Hover,
  type ReviewState,
} from "../state";
import { EXPLAIN, KIND } from "../kinds";
import { Md } from "./Md";
import { RefContext, type RefApi } from "./RefContext";
import { RailHeading } from "./RailHeading";

const FADE = "linear-gradient(to bottom, #000 calc(100% - 28px), transparent)";

function LineBadge({
  label,
  pressed,
  onClick,
}: {
  label: string;
  pressed: boolean;
  onClick: () => void;
}) {
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <button
          type="button"
          aria-pressed={pressed}
          onClick={onClick}
          className="-mt-0.5 mr-1.5 mb-3 inline-block cursor-pointer rounded-[4px] border border-line-2 py-[3px] pr-2.5 pl-2 text-[12.5px] leading-[18px] font-medium hover:border-[#5a554d] hover:bg-panel-2 aria-pressed:border-primary aria-pressed:bg-accent-bg aria-pressed:text-strong aria-pressed:shadow-[inset_0_1px_3px_rgba(0,0,0,.35)]"
        >
          ▸ {label}
        </button>
      </TooltipTrigger>
      <TooltipContent>Insert this line in the move list</TooltipContent>
    </Tooltip>
  );
}

export function ExplanationView({
  explanation,
  moment,
  next,
  game,
  state,
  dispatch,
  setHover,
}: {
  explanation: Explanation;
  moment: Moment | null;
  next: Moment | null;
  game: Review["game"];
  state: ReviewState;
  dispatch: Dispatch<Action>;
  setHover: (hover: Hover | null) => void;
}) {
  useEffect(() => () => setHover(null), [explanation.id, setHover]);
  const api = useMemo<RefApi>(
    () => ({
      resolve: (ref) => refTarget(state, explanation, ref),
      hover: setHover,
      play: (t) => dispatch({ type: "playPath", from: t.from, sans: t.sans }),
    }),
    [state, explanation, setHover, dispatch],
  );
  return (
    <RefContext.Provider value={api}>
      <header className="flex flex-col gap-0.5 border-b border-line px-5 pt-4 pb-3.5">
        <RailHeading
          word={moment ? "Analysis" : "Explanation"}
          dot={moment ? KIND[moment.kind].dot : EXPLAIN.dot}
          label={moveLabel(explanation.ply, explanation.move)}
          tooltip={moment ? KIND[moment.kind].label : EXPLAIN.label}
        />
        <Tooltip>
          <TooltipTrigger asChild>
            <div className="pl-[15px] text-[12px] whitespace-nowrap text-faint tabular-nums">
              {clockLine(game, explanation.ply)}
            </div>
          </TooltipTrigger>
          <TooltipContent>Clocks before this move</TooltipContent>
        </Tooltip>
      </header>
      <div
        key={explanation.id}
        className="min-h-0 flex-1 overflow-y-auto px-5 pt-1 pb-7 text-[15px] leading-[1.6]"
        style={{ maskImage: FADE, WebkitMaskImage: FADE }}
      >
        {explanation.sections.map((section) => (
          <section key={section.id} className="mt-5">
            <h3 className="mb-1.5 text-[15px] leading-[1.4] font-[650] text-strong">
              <Md text={section.heading} inline />
            </h3>
            {section.blocks.map((block, i) =>
              block.type === "text" ? (
                <div key={i} className="[&_p]:mb-2.5">
                  <Md text={block.text} />
                </div>
              ) : (
                <LineBadge
                  key={block.id}
                  label={block.label}
                  pressed={linePressed(
                    state,
                    explanation.ply,
                    block.moves.map((m) => m.san),
                  )}
                  onClick={() =>
                    dispatch({
                      type: "showLine",
                      from: explanation.ply,
                      sans: block.moves.map((m) => m.san),
                    })
                  }
                />
              ),
            )}
          </section>
        ))}
      </div>
      {next && (
        <footer className="flex justify-end border-t border-line px-3.5 py-2.5">
          <Button
            variant="outline"
            className="h-auto border-line-2 bg-transparent px-3 py-1.5 text-[13px] hover:bg-panel-2 hover:text-strong"
            onClick={() => dispatch({ type: "openMoment", ply: next.ply })}
          >
            Next moment
            <span className="mx-0.5 ml-1 font-semibold text-muted-foreground">
              {moveLabel(next.ply, game.moves[next.ply].san)}
            </span>
            →
          </Button>
        </footer>
      )}
    </RefContext.Provider>
  );
}
