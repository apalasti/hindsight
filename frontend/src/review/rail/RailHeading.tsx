import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from "@/components/ui/tooltip";

const DOT = { explain: "bg-explain" } as const;

export function RailHeading({
  word,
  dot,
  label,
  tooltip,
}: {
  word: string;
  dot: keyof typeof DOT;
  label: string;
  tooltip: string;
}) {
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <h2 className="flex items-center gap-[7px] text-[18px] leading-[1.3] font-semibold whitespace-nowrap">
          <span className={`size-2 shrink-0 rounded-full ${DOT[dot]}`} />
          <span className="font-medium text-muted-foreground">{word}</span>
          <span className="text-faint">·</span>
          <span className="font-bold text-strong">{label}</span>
        </h2>
      </TooltipTrigger>
      <TooltipContent>{tooltip}</TooltipContent>
    </Tooltip>
  );
}
