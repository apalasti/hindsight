import type { Review } from "@/api/types";
import { moveRows } from "@/lib/format";

const cell =
  "flex h-[27px] items-center pr-2 pl-2.5 font-medium hover:bg-panel-2 hover:text-strong";

export function MoveList({
  moves,
  result,
}: {
  moves: Review["game"]["moves"];
  result: Review["game"]["result"];
}) {
  return (
    <div className="min-h-0 flex-1 overflow-y-auto rounded-md bg-panel py-0.5">
      {moveRows(moves).map((row) => (
        <div key={row.number} className="grid grid-cols-[38px_1fr_1fr]">
          <div className="flex h-[27px] items-center justify-center bg-sunk text-[12px] text-faint tabular-nums">
            {row.number}.
          </div>
          <div className={cell}>{row.white}</div>
          <div className={cell}>{row.black}</div>
        </div>
      ))}
      <div className="py-2 text-center text-[13px] font-semibold text-muted-foreground">
        {result}
      </div>
    </div>
  );
}
