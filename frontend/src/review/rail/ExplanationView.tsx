import type { Explanation, Review } from "@/api/types";
import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import { clockLine, moveLabel } from "../explanation";
import { Md } from "./Md";
import { RailHeading } from "./RailHeading";

const FADE = "linear-gradient(to bottom, #000 calc(100% - 28px), transparent)";

function LineBadge({ label }: { label: string }) {
  return (
    <span className="-mt-0.5 mr-1.5 mb-3 inline-block rounded-[4px] border border-line-2 py-[3px] pr-2.5 pl-2 text-[12.5px] leading-[18px] font-medium">
      ▸ {label}
    </span>
  );
}

export function ExplanationView({
  explanation,
  game,
}: {
  explanation: Explanation;
  game: Review["game"];
}) {
  return (
    <>
      <header className="flex flex-col gap-0.5 border-b border-line px-5 pt-4 pb-3.5">
        <RailHeading
          word="Explanation"
          dot="explain"
          label={moveLabel(explanation.ply, explanation.move)}
          tooltip="Explanation"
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
                <LineBadge key={block.id} label={block.label} />
              ),
            )}
          </section>
        ))}
      </div>
    </>
  );
}
