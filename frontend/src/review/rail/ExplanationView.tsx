import { useContext } from "react";
import type { Review } from "@/api/types";
import { Button } from "@/components/ui/button";
import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import { clockLine, moveLabel } from "../explanation";
import { EXPLAIN, KIND } from "../kinds";
import { linePressed, type RailView } from "../view";
import { Md } from "./Md";
import { RailActionsContext } from "./RailActions";
import { RailHeading } from "./RailHeading";

const sans = (block: { moves: { san: string }[] }) =>
  block.moves.map((m) => m.san);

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
          className="-mt-0.5 mr-1.5 mb-3 inline-block cursor-pointer rounded-[4px] border border-line-2 py-[3px] pr-2.5 pl-2 text-[12.5px] leading-[18px] font-medium hover:border-line-3 hover:bg-panel-2 aria-pressed:border-primary aria-pressed:bg-accent-bg aria-pressed:text-strong aria-pressed:shadow-[inset_0_1px_3px_rgba(0,0,0,.35)]"
        >
          ▸ {label}
        </button>
      </TooltipTrigger>
      <TooltipContent>Insert this line in the move list</TooltipContent>
    </Tooltip>
  );
}

export function ExplanationView({
  view: { explanation, moment, next, line },
  game,
}: {
  view: Extract<RailView, { kind: "explanation" }>;
  game: Review["game"];
}) {
  const actions = useContext(RailActionsContext);
  return (
    <>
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
                  pressed={linePressed(line, explanation.ply, sans(block))}
                  onClick={() => actions.showLine(explanation.ply, sans(block))}
                />
              ),
            )}
          </section>
        ))}
      </div>
      {next && (
        <footer className="flex justify-end border-t border-line px-3.5 py-2.5">
          <Button variant="panel" onClick={() => actions.openMoment(next.ply)}>
            Next moment
            <span className="mx-0.5 ml-1 font-semibold text-muted-foreground">
              {moveLabel(next.ply, game.moves[next.ply].san)}
            </span>
            →
          </Button>
        </footer>
      )}
    </>
  );
}
